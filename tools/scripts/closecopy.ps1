# closes only the separate test copy
Get-Process larp -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "*RealCarBodies*" } | ForEach-Object { $_.CloseMainWindow() | Out-Null; "closing $($_.Id)"; if (-not $_.WaitForExit(15000)) { Stop-Process -Id $_.Id -Force; "ended" } else { "closed" } }
for ($i=0; $i -lt 20 -and (Get-Process larp -EA SilentlyContinue | ? { $_.Path -like "*RealCarBodies*" }); $i++) { Start-Sleep -m 500 }; Start-Sleep 2
