# Attendance bridge (shop PC → GameWala server)

A cloud VPS cannot reach a fingerprint/face machine that sits on the shop's Wi-Fi/LAN. This small agent runs on any
always-on PC in the shop, reads the machine(s) over the LAN and pushes punches to the server over HTTPS.
If the internet is down it keeps punches in `queue.sqlite3` and sends them later (no duplicates – the server also de-duplicates).

## Install (Windows)
1. Install Python 3.11+ (tick "Add to PATH").
2. Open this folder in Command Prompt:
   ```
   py -m pip install -r requirements.txt
   copy config.example.ini config.ini
   notepad config.ini
   ```
3. In the admin panel: **HR → Attendance → Machines & import → New key**. Paste the key in `config.ini`.
4. Test: `py bridge.py --test` (shows device + server status).
5. Run every 10 minutes with **Task Scheduler**: Action = `py`, Arguments = `bridge.py --once`, Start in = this folder,
   Trigger = every 10 minutes. (Or run `py bridge.py` as a service with NSSM.)

## Install (Linux)
```
python3 -m pip install -r requirements.txt
cp config.example.ini config.ini
crontab -e   →   */10 * * * * cd /opt/attendance-bridge && python3 bridge.py --once
```

## Test without a machine
`python bridge.py --simulate --once` sends fake punches for machine user IDs 101–108 (the demo staff).

## Other options
* **Local / same network**: if the server runs inside the shop network, skip the bridge – add the device in the admin with mode
  "Pull over LAN" and the server pulls it every 10 minutes (`manage.py run_scheduled` or Celery beat).
* **ADMS push**: many eSSL/ZKTeco models can push directly to `https://your-domain/iclock/cdata`. Set "Cloud server" on the
  device to your domain, register the device's serial number in the admin, mode "ADMS push".
* **File import**: if nothing else works, export the attendance log from the machine (USB) and upload it in
  **Machines & import → Import machine export file**.
