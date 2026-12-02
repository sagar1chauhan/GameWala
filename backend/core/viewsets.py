"""Base viewset used by every back-office module.

Gives: RBAC (module + action), row scoping (own/team/all), search, filters, ordering, CSV export,
soft delete with reason + dependency warnings, restore, audit log of create/update/delete."""
import csv
from decimal import Decimal

from django.contrib.contenttypes.models import ContentType
from django.db.models import Q
from django.db.models.fields.files import FieldFile
from django.forms.models import model_to_dict
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from audit.service import audit_log, diff_dict

from .models import Attachment, StatusHistory
from .permissions import VIEWSET_ACTION_MAP, ModulePermission, get_scope, has_perm, team_user_ids
from .uploads import DOC_EXT, make_webp_thumb, validate_upload


def snapshot(obj):
    try:
        data = model_to_dict(obj)
    except Exception:
        return {}
    clean = {}
    for k, v in data.items():
        if hasattr(v, "pk"):
            v = v.pk
        elif isinstance(v, (list, tuple)):
            v = [getattr(x, "pk", x) for x in v]
        elif isinstance(v, Decimal):
            v = str(v)
        elif hasattr(v, "isoformat"):
            v = v.isoformat()
        elif isinstance(v, FieldFile):
            v = v.name or ""  # empty file field: reading .url would raise ValueError
        clean[k] = v
    return clean


class GWModelViewSet(viewsets.ModelViewSet):
    module = None
    permission_classes = [ModulePermission]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = []
    ordering_fields = "__all__"
    ordering = ["-id"]
    filterset_fields = []          # exact match filters ?field=value
    date_filter_field = None       # enables ?date_from=&date_to=
    scope_fields = ("created_by",)  # used for own/team scoping (OR across fields)
    action_permissions = {}        # custom action -> rbac action
    export_fields = None
    audit = True

    # ---------- RBAC
    def get_required_action(self, request):
        act = self.action
        if act in self.action_permissions:
            return self.action_permissions[act]
        return VIEWSET_ACTION_MAP.get(act) or {"GET": "view"}.get(request.method, "edit")

    # ---------- queryset
    def apply_scope(self, qs):
        user = self.request.user
        scope = get_scope(user, self.module)
        if scope == "all" or not self.scope_fields:
            return qs
        ids = {user.id} if scope == "own" else team_user_ids(user)
        q = Q()
        for f in self.scope_fields:
            q |= Q(**{f"{f}__in": ids})
        return qs.filter(q)

    def apply_filters(self, qs):
        params = self.request.query_params
        for f in self.filterset_fields:
            val = params.get(f)
            if val not in (None, ""):
                if val in ("true", "false"):
                    val = val == "true"
                if isinstance(val, str) and "," in val:
                    qs = qs.filter(**{f"{f}__in": val.split(",")})
                else:
                    qs = qs.filter(**{f: val})
        if self.date_filter_field:
            if params.get("date_from"):
                qs = qs.filter(**{f"{self.date_filter_field}__date__gte": params["date_from"]})
            if params.get("date_to"):
                qs = qs.filter(**{f"{self.date_filter_field}__date__lte": params["date_to"]})
        return qs

    def get_queryset(self):
        qs = super().get_queryset()
        qs = self.apply_scope(qs)
        if self.action in ("list", "export"):
            qs = self.apply_filters(qs)
        return qs

    # ---------- audit hooks
    def perform_create(self, serializer):
        kwargs = {}
        model = serializer.Meta.model
        if any(f.name == "created_by" for f in model._meta.fields):
            kwargs["created_by"] = self.request.user
        obj = serializer.save(**kwargs)
        if self.audit:
            audit_log(self.request, "create", obj, module=self.module, after=snapshot(obj))
        return obj

    def perform_update(self, serializer):
        before = snapshot(serializer.instance)
        obj = serializer.save()
        if self.audit:
            after = snapshot(obj)
            b, a = diff_dict(before, after)
            if a:
                audit_log(self.request, "update", obj, module=self.module, before=b, after=a)
        return obj

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        reason = request.data.get("reason") or request.query_params.get("reason", "")
        confirm = str(request.data.get("confirm") or request.query_params.get("confirm", "")).lower() == "true"
        blockers = obj.delete_blockers() if hasattr(obj, "delete_blockers") else []
        if blockers and not confirm:
            return Response({"detail": "This record has linked data.", "blockers": blockers, "needs_confirm": True},
                            status=status.HTTP_409_CONFLICT)
        if hasattr(obj, "soft_delete"):
            obj.soft_delete(request.user, reason)
        else:
            return Response({"detail": "This record cannot be deleted."}, status=400)
        audit_log(request, "delete", obj, module=self.module, extra=reason)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=["post"])
    def bulk_delete(self, request):
        ids = request.data.get("ids") or []
        reason = request.data.get("reason", "")
        done, skipped = 0, []
        for obj in self.get_queryset().filter(pk__in=ids):
            if hasattr(obj, "delete_blockers") and obj.delete_blockers():
                skipped.append(obj.pk)
                continue
            obj.soft_delete(request.user, reason)
            audit_log(request, "delete", obj, module=self.module, extra=reason)
            done += 1
        return Response({"deleted": done, "skipped": skipped})

    # ---------- export
    @action(detail=False, methods=["get"])
    def export(self, request):
        qs = self.filter_queryset(self.get_queryset())[:20000]
        ser = self.get_serializer(qs, many=True)
        rows = ser.data
        fields = self.export_fields or (list(rows[0].keys()) if rows else [])
        resp = HttpResponse(content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="{self.module}-{timezone.localdate()}.csv"'
        resp.write("﻿")  # Excel friendly UTF-8 BOM
        w = csv.writer(resp)
        w.writerow(fields)
        for r in rows:
            out = []
            for f in fields:
                v = r.get(f, "")
                if isinstance(v, (dict, list)):
                    v = str(v)
                v = "" if v is None else str(v)
                if v[:1] in ("=", "+", "-", "@") and not v.replace(".", "", 1).lstrip("-").isdigit():
                    v = "'" + v  # CSV injection guard
                out.append(v)
            w.writerow(out)
        audit_log(request, "export", None, module=self.module, extra=f"{len(rows)} rows")
        return resp

    # ---------- attachments & history (available on every workflow model)
    @action(detail=True, methods=["get", "post"], url_path="attachments")
    def attachments(self, request, pk=None):
        obj = self.get_object()
        ct = ContentType.objects.get_for_model(obj.__class__)
        if request.method == "POST":
            if not has_perm(request.user, self.module, "edit") and not has_perm(request.user, self.module, "add"):
                return Response({"detail": "Not allowed."}, status=403)
            f = request.FILES.get("file")
            validate_upload(f, DOC_EXT)
            att = Attachment(content_type=ct, object_id=obj.pk, file=f, caption=request.data.get("caption", ""),
                             stage=request.data.get("stage", ""), uploaded_by=request.user)
            if not f.name.lower().endswith(".pdf"):
                att.thumb = make_webp_thumb(f)
            att.save()
        items = Attachment.objects.filter(content_type=ct, object_id=obj.pk).order_by("-id")
        return Response([attachment_json(a, request) for a in items])

    @action(detail=True, methods=["get"], url_path="history")
    def history(self, request, pk=None):
        obj = self.get_object()
        ct = ContentType.objects.get_for_model(obj.__class__)
        items = StatusHistory.objects.filter(content_type=ct, object_id=obj.pk).select_related("changed_by")
        return Response([history_json(h) for h in items])


def attachment_json(a, request=None):
    def url(f):
        if not f:
            return None
        return request.build_absolute_uri(f.url) if request else f.url

    return {"id": a.id, "url": url(a.file), "thumb": url(a.thumb) or url(a.file), "caption": a.caption,
            "stage": a.stage, "created_at": a.created_at}


def history_json(h):
    return {"id": h.id, "status": h.status, "note": h.note, "public_message": h.public_message,
            "by": h.changed_by.get_full_name() if h.changed_by else "", "at": h.created_at}


def add_history(obj, status_value, user=None, note="", public_message=""):
    ct = ContentType.objects.get_for_model(obj.__class__)
    return StatusHistory.objects.create(content_type=ct, object_id=obj.pk, status=status_value, note=note or "",
                                        public_message=public_message or "",
                                        changed_by=user if (user and user.is_authenticated) else None)


def get_history(obj):
    ct = ContentType.objects.get_for_model(obj.__class__)
    return StatusHistory.objects.filter(content_type=ct, object_id=obj.pk)