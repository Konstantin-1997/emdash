param([Parameter(Mandatory)][string]$Project, [string]$Task)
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
} catch {
    Add-Type -AssemblyName PresentationFramework
    [void][Windows.MessageBox]::Show($_.Exception.Message, 'KostaDev')
    exit 1
}
