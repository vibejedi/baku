# Clevo Control Center discovery

Before Baku can control a Naga laptop's own hardware (performance profiles, fans, keyboard light, battery charge
limit, GPU mode), we need to know how that model's Clevo software reaches it. Clevo publishes no interface, so
this is step one: a read-only look at what a real machine exposes.

## Run it

On the laptop, in PowerShell (Run as administrator shows more, but is not required):

```powershell
cd $HOME\baku\tools\clevo
powershell -ExecutionPolicy Bypass -File .\discover.ps1
```

It takes under a minute and writes `naga-clevo-report.json` and `naga-clevo-report.txt` to the Desktop. Run it
once on each model (LAKAN II, SIPAG I, the Anito) with the Clevo Control Center installed, and send the files.

## What it does and does not do

- Reads: model and BIOS version, the control software installed, its services and drivers, ACPI WMI devices,
  WMI namespaces, classes and the names of their methods, readings from classes that have no methods, thermal
  zones, fans, battery, and the names of the control software's registry keys.
- Never: calls a WMI method, writes the registry, changes a setting or touches the embedded controller.
  Reading a WMI data block runs the firmware's own read routine, which exists for reading.
- Leaves out serial numbers and UUIDs. The report still names the machine model and BIOS version.

## What comes next

1. From the reports, list the calls each model's Control Center uses (cross-checked with Clevo's documentation
   if Clevo sends it, and with open-source Clevo drivers such as TUXEDO's).
2. Add read-only readings to Baku first: fan speed, the current profile, the charge limit.
3. Add each setting only after it is tested on a spare unit of that model, and keep Baku's rule: it asks before
   it changes anything.
