param([Parameter(Mandatory)][string]$Project, [string]$Task, [ValidateSet('Terminals', 'Scripts')][string]$Panel)
$ErrorActionPreference = 'Stop'
try {
    Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
    $exe = Join-Path $env:LOCALAPPDATA 'Programs\Emdash Kosta Demo\Emdash.exe'
    Start-Process -FilePath $exe
    function Open-Button([string]$Name) {
        $limit = (Get-Date).AddSeconds(35)
        $condition = [Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty, $Name)
        do {
            $process = Get-Process -Name Emdash -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -eq "Emdash" -and $_.Path -eq $exe } | Select-Object -First 1
            if ($process) {
                $window = [Windows.Automation.AutomationElement]::FromHandle($process.MainWindowHandle)
                $button = $window.FindFirst([Windows.Automation.TreeScope]::Descendants, $condition)
                if ($button -and $button.Current.IsEnabled) {
                    $button.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
                    return
                }
            }
            Start-Sleep -Milliseconds 400
        } while ((Get-Date) -lt $limit)
        throw "Emdash could not open '$Name'. Check the project and its machine in Emdash."
    }
    Open-Button "Open project $Project"
    if ($Task) { Open-Button "Open task $Task" }
    if ($Panel) {
        $limit = (Get-Date).AddSeconds(15)
        do {
            $nameProperty = [Windows.Automation.AutomationElement]::NameProperty
            $typeProperty = [Windows.Automation.AutomationElement]::ControlTypeProperty
            $tabQuery = [Windows.Automation.AndCondition]::new(
                [Windows.Automation.PropertyCondition]::new($nameProperty, $Panel),
                [Windows.Automation.PropertyCondition]::new($typeProperty, [Windows.Automation.ControlType]::TabItem))
            $proc = Get-Process -Name Emdash | Where-Object { $_.MainWindowTitle -eq 'Emdash' -and $_.Path -eq $exe } | Select-Object -First 1
            if ($proc) {
                $window = [Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
                $tab = $window.FindFirst([Windows.Automation.TreeScope]::Descendants, $tabQuery)
                if (!$tab) {
                    $anchor = $window.FindFirst([Windows.Automation.TreeScope]::Descendants,
                        [Windows.Automation.PropertyCondition]::new($nameProperty, 'Open in options'))
                    if ($anchor) {
                        $controls = $window.FindAll([Windows.Automation.TreeScope]::Descendants, [Windows.Automation.Condition]::TrueCondition)
                        $pastAnchor = $false
                        foreach ($control in $controls) {
                            if ($control.Current.Name -eq 'Open in options') { $pastAnchor = $true; continue }
                            if (!$pastAnchor) { continue }
                            if ($control.Current.Name) { break }
                            $toggle = $null
                            if ($control.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern, [ref]$toggle)) {
                                if ($toggle.Current.ToggleState -eq 'Off') { $toggle.Toggle() }
                                break
                            }
                        }
                    }
                }
            }
            if ($tab) {
                $tab.GetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern).Select()
                Start-Sleep -Milliseconds 400
                $empty = $window.FindFirst([Windows.Automation.TreeScope]::Descendants,
                    [Windows.Automation.PropertyCondition]::new($nameProperty, 'No terminals yet'))
                if ($Panel -eq 'Terminals' -and $empty) { Open-Button 'New terminal' }
                break
            }
            Start-Sleep -Milliseconds 250
        } while ((Get-Date) -lt $limit)
        if (!$tab) { throw "Open the terminal drawer with Ctrl+J and select $Panel." }
    }
} catch {
    Add-Type -AssemblyName PresentationFramework
    [void][Windows.MessageBox]::Show($_.Exception.Message, 'KostaDev')
    exit 1
}
