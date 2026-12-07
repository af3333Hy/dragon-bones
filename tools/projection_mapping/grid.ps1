Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$scr = [System.Windows.Forms.Screen]::AllScreens | Where-Object { -not $_.Primary } | Select-Object -First 1
$b = $scr.Bounds
$f = New-Object System.Windows.Forms.Form
$f.FormBorderStyle = 'None'; $f.StartPosition = 'Manual'; $f.Bounds = $b; $f.TopMost = $true; $f.BackColor = 'Black'; $f.ShowInTaskbar = $false
$f.Add_Paint({ param($s, $e)
  $g = $e.Graphics; $W = $s.ClientSize.Width; $H = $s.ClientSize.Height
  $pen = New-Object System.Drawing.Pen ([System.Drawing.Color]::White), 2
  $font = New-Object System.Drawing.Font 'Arial', 20, ([System.Drawing.FontStyle]::Bold)
  $L = 'ABCDEFGHIJK'
  for ($i = 0; $i -le 10; $i++) { $x = [int]($W * $i / 10); if ($x -ge $W) { $x = $W - 2 }; $g.DrawLine($pen, $x, 0, $x, $H); $y = [int]($H * $i / 10); if ($y -ge $H) { $y = $H - 2 }; $g.DrawLine($pen, 0, $y, $W, $y) }
  for ($i = 0; $i -lt 10; $i++) { for ($j = 0; $j -lt 10; $j++) {
    $g.DrawString(($L[$j] + [string]$i), $font, [System.Drawing.Brushes]::Yellow, [float]($W * $i / 10 + 6), [float]($H * $j / 10 + 4)) } }
})
$t = New-Object System.Windows.Forms.Timer; $t.Interval = 1200000; $t.Add_Tick({ $f.Close() }); $t.Start()
[System.Windows.Forms.Application]::Run($f)
