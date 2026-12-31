# waitfront.ps1: after a start, restart or crash of my test copy: on the start screen bring its window to the front once, press Shift once, then wait for the world.
Add-Type 'using System;using System.Runtime.InteropServices;public class WF{[DllImport("user32.dll")]public static extern IntPtr GetForegroundWindow();[DllImport("user32.dll")]public static extern bool ShowWindow(IntPtr h,int n);[DllImport("user32.dll")]public static extern bool SetForegroundWindow(IntPtr h);[DllImport("user32.dll")]public static extern void keybd_event(byte v,byte s,uint f,UIntPtr e);}'
$done=$false; $asked=$false; $n=0; $press=0
for($i=0;$i -lt 1500;$i++){ $p=Get-Process larp -EA SilentlyContinue | ? {$_.Path -like '*RealCarBodies*'} | Select -First 1; if(!$p){ if($i -lt 90){Start-Sleep 2;continue}; 'game closed';exit 1}
 $h=$p.MainWindowHandle; $d=0; if($p.MainWindowTitle -match '(\d+) draws'){$d=[int]$matches[1]}; if($d -gt 500){'in the world';exit 0}
 if($d -ge 10 -and $d -le 11){$n++}else{$n=0}
 if(!$done -and $n -ge 4 -and !$asked){ $asked=$true; [WF]::SetForegroundWindow($h)|Out-Null; Start-Sleep -m 500; if([WF]::GetForegroundWindow() -ne $h){[WF]::ShowWindow($h,6)|Out-Null; Start-Sleep -m 400; [WF]::ShowWindow($h,9)|Out-Null; Start-Sleep -m 700} }
 if(!$done -and $n -ge 4 -and [WF]::GetForegroundWindow() -eq $h){ [WF]::keybd_event(0xA0,0x2A,0,[UIntPtr]::Zero); Start-Sleep -m 400; [WF]::keybd_event(0xA0,0x2A,2,[UIntPtr]::Zero); $done=$true; $press++; $n=0; "Shift pressed ($press)" }
 # test copy only: a press that came too early is lost; still on the start screen 16 s later = again, 3 times at most
 if($done -and $press -lt 3 -and $n -ge 8){ $done=$false; $asked=$false }
 Start-Sleep 2 }
'not yet'; exit 1
