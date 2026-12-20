<#
  Clevo Control Center discovery for Baku. READ-ONLY.

  It lists what the laptop's Clevo/OEM software exposes to Windows: installed control apps, services, drivers,
  ACPI WMI devices, WMI classes and their method names, and the values of WMI classes that only hold readings.
  It never calls a WMI method, never writes to the registry, never changes a setting and never touches the
  embedded controller. Serial numbers and UUIDs are left out of the report.

  Run in PowerShell (Run as administrator shows more, but is not required):
      powershell -ExecutionPolicy Bypass -File .\discover.ps1
  It writes naga-clevo-report.json and naga-clevo-report.txt to your Desktop. Send both to the Baku team.
#>
$ErrorActionPreference = 'SilentlyContinue'
$pattern = 'clevo|control ?center|insyde|hotkey|flexi|uniwill|tongfang|oem|fan|keyboard|kbd|rgb|led|battery|charg|gpu|mux|optimus|thermal|perf'
$started = Get-Date
$report = [ordered]@{
  tool = 'naga clevo discovery 1'
  when = $started.ToString('s')
  admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
  notes = @()
}
function Note($text) { $script:report.notes += $text }
function Safe($block, $what) {
  try { & $block } catch { Note ("Could not read " + $what + ": " + $_.Exception.Message); $null }
}
$drop = 'SerialNumber|UUID|IdentifyingNumber|ProcessorId|Serial'

# 1. The machine (no serial numbers)
$report.machine = Safe {
  $cs = Get-CimInstance Win32_ComputerSystem
  $bios = Get-CimInstance Win32_BIOS
  $board = Get-CimInstance Win32_BaseBoard
  [ordered]@{
    manufacturer = $cs.Manufacturer; model = $cs.Model; systemFamily = $cs.SystemFamily; sku = $cs.SystemSKUNumber
    biosVendor = $bios.Manufacturer; biosVersion = $bios.SMBIOSBIOSVersion; biosDate = $bios.ReleaseDate
    boardMaker = $board.Manufacturer; boardProduct = $board.Product
    cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1).Name
    gpus = @(Get-CimInstance Win32_VideoController | ForEach-Object { [ordered]@{ name = $_.Name; driver = $_.DriverVersion } })
    windows = (Get-CimInstance Win32_OperatingSystem).Caption + ' ' + (Get-CimInstance Win32_OperatingSystem).Version
  }
} 'the machine'

# 2. Installed control software (desktop programs and Store apps)
$report.programs = Safe {
  $keys = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
  @(Get-ItemProperty $keys | Where-Object { $_.DisplayName -match $pattern -or $_.Publisher -match 'clevo|insyde' } |
    ForEach-Object { [ordered]@{ name = $_.DisplayName; version = $_.DisplayVersion; publisher = $_.Publisher; folder = $_.InstallLocation } })
} 'installed programs'
$report.storeApps = Safe {
  @(Get-AppxPackage | Where-Object { $_.Name -match $pattern -or $_.Publisher -match 'clevo' } |
    ForEach-Object { [ordered]@{ name = $_.Name; version = $_.Version.ToString(); publisher = $_.Publisher; folder = $_.InstallLocation } })
} 'Store apps'

# 3. Services and running processes that belong to it
$report.services = Safe {
  @(Get-CimInstance Win32_Service | Where-Object { $_.Name -match $pattern -or $_.DisplayName -match $pattern -or $_.PathName -match 'clevo|control ?center|insyde' } |
    ForEach-Object { [ordered]@{ name = $_.Name; display = $_.DisplayName; state = $_.State; start = $_.StartMode; path = $_.PathName } })
} 'services'
$report.processes = Safe {
  @(Get-Process | Where-Object { $_.ProcessName -match $pattern -or $_.Path -match 'clevo|control ?center|insyde' } |
    ForEach-Object { [ordered]@{ name = $_.ProcessName; path = $_.Path } } | Sort-Object { $_.name } -Unique)
} 'processes'

# 4. Drivers and devices, including ACPI WMI devices (PNP0C14), which is how OEM tools usually reach the EC
$report.drivers = Safe {
  @(Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.Manufacturer -match 'clevo|insyde|uniwill' -or $_.DeviceName -match $pattern -or $_.HardWareID -match 'PNP0C14|CLV|INSY' } |
    ForEach-Object { [ordered]@{ device = $_.DeviceName; maker = $_.Manufacturer; version = $_.DriverVersion; inf = $_.InfName; hardwareId = $_.HardWareID; class = $_.DeviceClass } })
} 'drivers'

# 5. WMI: every namespace, then classes in the likely ones. Method NAMES are listed; no method is ever called.
$report.namespaces = Safe {
  $found = New-Object System.Collections.ArrayList
  $queue = New-Object System.Collections.Queue; $queue.Enqueue('root')
  while ($queue.Count -gt 0 -and $found.Count -lt 400) {
    $ns = $queue.Dequeue(); [void]$found.Add($ns)
    Get-CimInstance -Namespace $ns -ClassName __Namespace | ForEach-Object { $queue.Enqueue($ns + '/' + $_.Name) }
  }
  @($found)
} 'WMI namespaces'
$skip = '^(__|CIM_|MSFT_|Win32_|MSNdis|MSiSCSI|MSStorageDriver|MSDiskDriver|MSSerial|MSParallel|MSKeyboard|MSMouse|MSRedbook|MSChangerParameters|MSTape|MSPower_|MSTapeDriver|WMI_|RegistryKey|RegistryValue|RegistryTree)'
$targets = @('root/wmi') + @($report.namespaces | Where-Object { $_ -match 'clevo|oem|insyde|uniwill|control|hotkey' })
$report.wmiClasses = @()
foreach ($ns in $targets) {
  $classes = Safe { Get-CimClass -Namespace $ns } ('classes in ' + $ns)
  foreach ($c in @($classes)) {
    if (-not $c) { continue }
    $name = $c.CimClassName
    $interesting = ($ns -ne 'root/wmi') -or ($name -notmatch $skip)
    if (-not $interesting) { continue }
    $entry = [ordered]@{
      namespace = $ns; class = $name
      guid = ($c.CimClassQualifiers | Where-Object { $_.Name -eq 'guid' }).Value
      properties = @($c.CimClassProperties | ForEach-Object { $_.Name + ':' + $_.CimType })
      methods = @($c.CimClassMethods | ForEach-Object { $_.Name + '(' + (($_.Parameters | ForEach-Object { $_.Name + ':' + $_.CimType }) -join ', ') + ')' })
      readings = @()
    }
    # Read instance values only for classes with no methods (pure readings). Reading an instance calls nothing.
    if ($entry.methods.Count -eq 0) {
      $rows = Safe { Get-CimInstance -Namespace $ns -ClassName $name | Select-Object -First 5 } ($ns + ' ' + $name)
      foreach ($r in @($rows)) {
        if (-not $r) { continue }
        $vals = [ordered]@{}
        foreach ($p in $r.CimInstanceProperties) { if ($p.Name -notmatch $drop) { $vals[$p.Name] = $p.Value } }
        $entry.readings += $vals
      }
    }
    $report.wmiClasses += $entry
  }
}

# 6. Standard readings Baku may use: thermal zones and fans (admin often needed for thermal zones)
$report.thermalZones = Safe { @(Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature | ForEach-Object { [ordered]@{ zone = $_.InstanceName; celsius = [math]::Round($_.CurrentTemperature / 10 - 273.15, 1) } }) } 'thermal zones'
$report.fans = Safe { @(Get-CimInstance Win32_Fan | ForEach-Object { [ordered]@{ name = $_.Name; status = $_.Status; desiredSpeed = $_.DesiredSpeed } }) } 'fans'
$report.battery = Safe { @(Get-CimInstance Win32_Battery | ForEach-Object { [ordered]@{ name = $_.Name; charge = $_.EstimatedChargeRemaining; status = $_.BatteryStatus } }) } 'battery'

# 7. Registry key NAMES that look like the control software's settings (names only, no values)
$report.registryKeys = Safe {
  @('HKLM:\SOFTWARE', 'HKLM:\SOFTWARE\WOW6432Node', 'HKCU:\SOFTWARE') | ForEach-Object {
    $root = $_
    Get-ChildItem $root | Where-Object { $_.PSChildName -match 'clevo|control ?center|insyde|hotkey|uniwill|oem' } | ForEach-Object {
      $k = $_
      [ordered]@{ key = $k.Name; subkeys = @(Get-ChildItem $k.PSPath | Select-Object -First 40 | ForEach-Object { $_.PSChildName }); valueNames = @($k.GetValueNames()) }
    }
  }
} 'registry keys'

$report.seconds = [math]::Round(((Get-Date) - $started).TotalSeconds, 1)
$desk = [Environment]::GetFolderPath('Desktop')
$json = Join-Path $desk 'naga-clevo-report.json'
$txt = Join-Path $desk 'naga-clevo-report.txt'
$report | ConvertTo-Json -Depth 8 | Out-File -Encoding utf8 $json

$lines = @('Naga Clevo discovery report, ' + $report.when, '')
$m = $report.machine
if ($m) { $lines += ('Machine: ' + $m.manufacturer + ' ' + $m.model + ' (board ' + $m.boardProduct + ', BIOS ' + $m.biosVersion + ')'); $lines += ('CPU: ' + $m.cpu); $lines += ('GPU: ' + (($m.gpus | ForEach-Object { $_.name }) -join ', ')) }
$lines += ('Run as administrator: ' + $report.admin)
$lines += ''
$lines += 'Control software:'; $lines += @($report.programs | ForEach-Object { '  ' + $_.name + ' ' + $_.version + ' (' + $_.publisher + ')' }) + @($report.storeApps | ForEach-Object { '  [Store] ' + $_.name + ' ' + $_.version })
$lines += 'Services:'; $lines += @($report.services | ForEach-Object { '  ' + $_.name + ' [' + $_.state + '] ' + $_.path })
$lines += 'Drivers:'; $lines += @($report.drivers | ForEach-Object { '  ' + $_.device + ' (' + $_.maker + ' ' + $_.version + ')' })
$lines += 'WMI classes with methods (not called):'
$lines += @($report.wmiClasses | Where-Object { $_.methods.Count -gt 0 } | ForEach-Object { '  ' + $_.namespace + ' ' + $_.class + ' guid ' + $_.guid + ': ' + ($_.methods -join '; ') })
$lines += 'Thermal zones:'; $lines += @($report.thermalZones | ForEach-Object { '  ' + $_.zone + ' ' + $_.celsius + ' C' })
$lines += 'Notes:'; $lines += @($report.notes | ForEach-Object { '  ' + $_ })
$lines | Out-File -Encoding utf8 $txt

Write-Host ''
Write-Host ('Done in ' + $report.seconds + ' s. Nothing on this laptop was changed.')
Write-Host ('Report: ' + $json)
Write-Host ('Summary: ' + $txt)
