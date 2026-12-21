Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$form = New-Object System.Windows.Forms.Form
$form.Text = "Jarvis AI OS — Control Panel"
$form.Size = New-Object System.Drawing.Size(380, 290)
$form.StartPosition = "CenterScreen"
$form.BackColor = [System.Drawing.Color]::FromArgb(17, 17, 22)
$form.ForeColor = [System.Drawing.Color]::White
$form.FormBorderStyle = "FixedDialog"
$form.MaximizeBox = $false

$title = New-Object System.Windows.Forms.Label
$title.Text = "JARVIS AI OS — MANAGER"
$title.Font = New-Object System.Drawing.Font("Segoe UI", 12, [System.Drawing.FontStyle]::Bold)
$title.ForeColor = [System.Drawing.Color]::FromArgb(10, 132, 255)
$title.Location = New-Object System.Drawing.Point(20, 16)
$title.AutoSize = $true
$form.Controls.Add($title)

$status = New-Object System.Windows.Forms.Label
$status.Text = "Ready — pick a mode below."
$status.Font = New-Object System.Drawing.Font("Segoe UI", 9)
$status.ForeColor = [System.Drawing.Color]::LightGray
$status.Location = New-Object System.Drawing.Point(20, 46)
$status.Size = New-Object System.Drawing.Size(330, 22)
$form.Controls.Add($status)

function New-Btn($text, $y, $bg) {
    $b = New-Object System.Windows.Forms.Button
    $b.Text = $text
    $b.Location = New-Object System.Drawing.Point(20, $y)
    $b.Size = New-Object System.Drawing.Size(325, 36)
    $b.BackColor = $bg
    $b.ForeColor = [System.Drawing.Color]::White
    $b.FlatStyle = "Flat"
    $b.Font = New-Object System.Drawing.Font("Segoe UI", 9.5, [System.Drawing.FontStyle]::Bold)
    return $b
}

$btnWeb = New-Btn "Start Web App (localhost:8000)" 78 ([System.Drawing.Color]::FromArgb(10, 132, 255))
$btnMob = New-Btn "Start Mobile Server (LAN + ngrok)" 122 ([System.Drawing.Color]::FromArgb(48, 125, 78))
$btnVoice = New-Btn "Start Wake-Word Voice (Hey Jarvis)" 166 ([System.Drawing.Color]::FromArgb(108, 72, 168))
$btnStop = New-Btn "Clean Media & Show Bridge Status" 210 ([System.Drawing.Color]::FromArgb(60, 60, 70))

$btnWeb.Add_Click({ Start-Process "powershell" "-NoExit -Command `"jarvis web`""; $status.Text = "Launched: jarvis web" })
$btnMob.Add_Click({ Start-Process "powershell" "-NoExit -Command `"jarvis mobile`""; $status.Text = "Launched: jarvis mobile" })
$btnVoice.Add_Click({ Start-Process "powershell" "-NoExit -Command `"jarvis voice --speak --wake`""; $status.Text = "Launched: jarvis voice --speak --wake" })
$btnStop.Add_Click({ Start-Process "powershell" "-NoExit -Command `"jarvis clean; jarvis status; jarvis bridge`""; $status.Text = "Ran clean + status + bridge" })

$form.Controls.AddRange(@($btnWeb, $btnMob, $btnVoice, $btnStop))
[void]$form.ShowDialog()
