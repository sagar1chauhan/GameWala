import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";
import { Loading } from "./components/ui";
import StoreLayout from "./store/StoreLayout";

// code-split every screen
const L = (loader, name = "default") => lazy(() => loader().then((m) => ({ default: m[name] })));
const admin = {
  layout: L(() => import("./admin/AdminLayout")),
  auth: () => import("./admin/pages/Auth"), cust: () => import("./admin/pages/Customers"), bill: () => import("./admin/pages/Billing"),
  wf: () => import("./admin/pages/Workflow"), com: () => import("./admin/pages/Commerce"), crm: () => import("./admin/pages/CRM"),
  adm: () => import("./admin/pages/Admin"), hr: () => import("./admin/pages/HR"),
};
const AdminLayout = admin.layout;
const StaffLogin = L(admin.auth, "StaffLogin");
const Profile = L(admin.auth, "Profile");
const Dashboard = L(() => import("./admin/pages/Dashboard"));
const MyPanel = L(() => import("./admin/pages/MyPanel"));
const POS = L(() => import("./admin/pages/POS"));
const CustomerList = L(admin.cust, "CustomerList");
const NewCustomer = L(admin.cust, "NewCustomer");
const Customer360 = L(admin.cust, "Customer360");
const InvoiceList = L(admin.bill, "InvoiceList");
const InvoiceDetail = L(admin.bill, "InvoiceDetail");
const CreditNotes = L(admin.bill, "CreditNotes");
const Reports = L(admin.bill, "Reports");
const WorkflowList = L(admin.wf, "WorkflowList");
const WorkflowDetail = L(admin.wf, "WorkflowDetail");
const RepairIntake = L(admin.wf, "RepairIntake");
const ReturnNew = L(admin.wf, "ReturnNew");
const SimpleNew = L(admin.wf, "SimpleNew");
const Products = L(admin.com, "Products");
const CatalogSetup = L(admin.com, "CatalogSetup");
const Inventory = L(admin.com, "Inventory");
const Coupons = L(admin.com, "Coupons");
const Website = L(admin.com, "Website");
const Reviews = L(admin.com, "Reviews");
const Orders = L(admin.com, "Orders");
const OrderDetail = L(admin.com, "OrderDetail");
const Payments = L(admin.com, "Payments");
const Shipments = L(admin.com, "Shipments");
const CRM = L(admin.crm, "default");
const WhatsApp = L(admin.crm, "WhatsApp");
const Staff = L(admin.adm, "Staff");
const Roles = L(admin.adm, "Roles");
const Settings = L(admin.adm, "Settings");
const Notifications = L(admin.adm, "Notifications");
const Trash = L(admin.adm, "Trash");
const Audit = L(admin.adm, "Audit");
const Attendance = L(admin.hr, "Attendance");
const Leaves = L(admin.hr, "Leaves");
const Payroll = L(admin.hr, "Payroll");
const Employees = L(admin.hr, "Employees");

const st = {
  checkout: () => import("./store/pages/Checkout"), account: () => import("./store/pages/Account"), pub: () => import("./store/pages/Public"),
};
const Home = L(() => import("./store/pages/Home"));
const Listing = L(() => import("./store/pages/Listing"));
const Product = L(() => import("./store/pages/Product"));
const Cart = L(st.checkout, "Cart");
const Checkout = L(st.checkout, "Checkout");
const OrderPage = L(st.checkout, "OrderPage");
const OtpLogin = L(st.account, "OtpLogin");
const Account = L(st.account, "Account");
const RepairRequest = L(st.account, "RepairRequest");
const ReturnRequest = L(st.account, "ReturnRequest");
const ExchangeRequest = L(st.account, "ExchangeRequest");
const SellRequest = L(st.account, "SellRequest");
const Track = L(st.pub, "Track");
const Onboard = L(st.pub, "Onboard");
const Estimate = L(st.pub, "Estimate");
const Offer = L(st.pub, "Offer");
const GameLists = L(st.pub, "GameLists");
const CmsPage = L(st.pub, "CmsPage");
const FAQ = L(st.pub, "FAQ");
const Contact = L(st.pub, "Contact");
const NotFound = L(st.pub, "NotFound");

const WF = ["repairs", "returns", "exchanges", "sell-requests"];

export default function App() {
  return (
    <Suspense fallback={<div className="center-page"><span className="spin" /></div>}>
      <Routes>
        <Route path="/staff/login" element={<StaffLogin />} />
        <Route path="/onboard/:token" element={<Onboard />} />
        <Route path="/admin" element={<AdminLayout />}>
          <Route index element={<Dashboard />} />
          <Route path="my" element={<MyPanel />} />
          <Route path="profile" element={<Profile />} />
          <Route path="billing" element={<InvoiceList />} />
          <Route path="billing/new" element={<POS />} />
          <Route path="billing/credit-notes" element={<CreditNotes />} />
          <Route path="billing/:id" element={<InvoiceDetail />} />
          <Route path="reports" element={<Reports />} />
          <Route path="customers" element={<CustomerList />} />
          <Route path="customers/new" element={<NewCustomer />} />
          <Route path="customers/:id" element={<Customer360 />} />
          <Route path="crm" element={<CRM />} />
          <Route path="whatsapp" element={<WhatsApp />} />
          {WF.map((k) => <Route key={k} path={k} element={<WorkflowList kind={k} />} />)}
          {WF.map((k) => <Route key={k + "d"} path={`${k}/:id`} element={<WorkflowDetail kind={k} />} />)}
          <Route path="repairs/new" element={<RepairIntake />} />
          <Route path="returns/new" element={<ReturnNew />} />
          <Route path="exchanges/new" element={<SimpleNew kind="exchanges" />} />
          <Route path="sell-requests/new" element={<SimpleNew kind="sell-requests" />} />
          <Route path="orders" element={<Orders />} />
          <Route path="orders/:id" element={<OrderDetail />} />
          <Route path="payments" element={<Payments />} />
          <Route path="shipments" element={<Shipments />} />
          <Route path="products" element={<Products />} />
          <Route path="catalog" element={<CatalogSetup />} />
          <Route path="inventory" element={<Inventory />} />
          <Route path="coupons" element={<Coupons />} />
          <Route path="website" element={<Website />} />
          <Route path="reviews" element={<Reviews />} />
          <Route path="hr/attendance" element={<Attendance />} />
          <Route path="hr/leaves" element={<Leaves />} />
          <Route path="hr/payroll" element={<Payroll />} />
          <Route path="hr/employees" element={<Employees />} />
          <Route path="staff" element={<Staff />} />
          <Route path="roles" element={<Roles />} />
          <Route path="notifications" element={<Notifications />} />
          <Route path="settings" element={<Settings />} />
          <Route path="audit" element={<Audit />} />
          <Route path="trash" element={<Trash />} />
          <Route path="*" element={<NotFound />} />
        </Route>
        <Route element={<StoreLayout />}>
          <Route path="/" element={<Home />} />
          <Route path="/category/:slug" element={<Listing />} />
          <Route path="/search" element={<Listing />} />
          <Route path="/product/:slug" element={<Product />} />
          <Route path="/cart" element={<Cart />} />
          <Route path="/checkout" element={<Checkout />} />
          <Route path="/order/:number" element={<OrderPage />} />
          <Route path="/login" element={<OtpLogin />} />
          <Route path="/account" element={<Account />} />
          <Route path="/account/return" element={<ReturnRequest />} />
          <Route path="/repair" element={<RepairRequest />} />
          <Route path="/exchange" element={<ExchangeRequest />} />
          <Route path="/sell" element={<SellRequest />} />
          <Route path="/track" element={<Track />} />
          <Route path="/estimate/:token" element={<Estimate />} />
          <Route path="/offer/:kind/:token" element={<Offer />} />
          <Route path="/games" element={<GameLists />} />
          <Route path="/page/:slug" element={<CmsPage />} />
          <Route path="/faq" element={<FAQ />} />
          <Route path="/contact" element={<Contact />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Suspense>
  );
}

export const __Loading = Loading;
