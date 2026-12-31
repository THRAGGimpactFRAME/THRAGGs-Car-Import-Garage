# keys.ps1 <step>... : menu keys for the mod shop test, ONLY into my test clone's window.
# steps: shift r up down left right enter esc q e tab space | <key>:<ms> = hold | +seconds | snap:<name> (picture into tools/scratch-view). Stops as soon as another window is in front; gives the old window back at the end.
param([Parameter(ValueFromRemainingArguments=$true)][string[]]$Steps)
Add-Type 'using System;using System.Runtime.InteropServices;public class KY{[StructLayout(LayoutKind.Sequential)]public struct I{public uint s;public uint t;}[DllImport("user32.dll")]public static extern bool GetLastInputInfo(ref I i);[DllImport("user32.dll")]public static extern IntPtr GetForegroundWindow();[DllImport("user32.dll")]public static extern int GetWindowThreadProcessId(IntPtr h,out int p);[DllImport("user32.dll")]public static extern bool ShowWindow(IntPtr h,int n);[DllImport("user32.dll")]public static extern bool SetForegroundWindow(IntPtr h);[DllImport("user32.dll")]public static extern void keybd_event(byte v,byte s,uint f,UIntPtr e);}'
$map=@{f6=@(0x75,0x40,0);shift=@(0xA0,0x2A,0);r=@(0x52,0x13,0);up=@(0x26,0x48,1);down=@(0x28,0x50,1);left=@(0x25,0x4B,1);right=@(0x27,0x4D,1);enter=@(0x0D,0x1C,0);esc=@(0x1B,0x01,0);q=@(0x51,0x10,0);e=@(0x45,0x12,0);tab=@(0x09,0x0F,0);space=@(0x20,0x39,0);c=@(0x43,0x2E,0);caps=@(0x14,0x3A,0);w=@(0x57,0x11,0);s=@(0x53,0x1F,0);a=@(0x41,0x1E,0);d=@(0x44,0x20,0);f=@(0x46,0x21,0)}
$p=Get-Process larp -EA SilentlyContinue | ? {$_.Path -like '*RealCarBodies\build\main\*'} | Select -First 1; if(!$p){'test clone not running';exit 1}
$h=$p.MainWindowHandle; $old=[KY]::GetForegroundWindow()
if($old -ne $h){ for($i=0;$i -lt 40;$i++){ $x=New-Object KY+I; $x.s=8; [void][KY]::GetLastInputInfo([ref]$x); if(([Environment]::TickCount-$x.t) -gt 1200){break}; Start-Sleep -m 500 }   # not while the user is typing
 for($i=0;$i -lt 3 -and [KY]::GetForegroundWindow() -ne $h;$i++){ [void][KY]::SetForegroundWindow($h); Start-Sleep -m 500; if([KY]::GetForegroundWindow() -ne $h){[void][KY]::ShowWindow($h,6);Start-Sleep -m 300;[void][KY]::ShowWindow($h,9);Start-Sleep -m 900} } }
$bad=$false; if($old -ne $h){Start-Sleep -m 700}
foreach($s in $Steps){ if($s[0] -eq '+'){Start-Sleep -m ([int](1000*[double]$s.Substring(1)));continue}
 if($s -like 'snap:*'){ & "$PSScriptRoot\shot.ps1" "$PSScriptRoot\..\..\tools\scratch-view\$($s.Substring(5)).png" | Out-Null; continue }
 $hold=90; if($s -match '^(\w+):(\d+)$'){$s=$matches[1];$hold=[int]$matches[2]}
 if(!$map.ContainsKey($s)){"unknown $s";$bad=$true;break}
 if([KY]::GetForegroundWindow() -ne $h){$q=0; [void][KY]::GetWindowThreadProcessId([KY]::GetForegroundWindow(),[ref]$q); "another window is in front ($((Get-Process -Id $q -EA SilentlyContinue).ProcessName)): stopped before $s";$bad=$true;break}
 $k=$map[$s]; [KY]::keybd_event($k[0],$k[1],$k[2],[UIntPtr]::Zero); Start-Sleep -m $hold; [KY]::keybd_event($k[0],$k[1],$k[2]+2,[UIntPtr]::Zero); Start-Sleep -m 350 }
if($old -ne $h -and $old -ne [IntPtr]::Zero){ [void][KY]::SetForegroundWindow($old) }
if(!$bad){'ok'}
