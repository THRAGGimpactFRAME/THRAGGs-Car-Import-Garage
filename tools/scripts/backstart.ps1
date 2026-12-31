# backstart.ps1: after startrehearsal.sh, the test copy's window goes to desktop 2 as soon as it is there; on the start screen it waits until mouse and keyboard rest for 4 s,
# comes to the front for about a second, gets one Shift, and the user's window is in front again. Then waits for the world.
Add-Type 'using System;using System.Runtime.InteropServices;public class BS{[StructLayout(LayoutKind.Sequential)]public struct L{public uint s;public uint t;}[DllImport("user32.dll")]public static extern bool GetLastInputInfo(ref L l);[DllImport("user32.dll")]public static extern IntPtr GetForegroundWindow();[DllImport("user32.dll")]public static extern bool SetForegroundWindow(IntPtr h);[DllImport("user32.dll")]public static extern uint GetWindowThreadProcessId(IntPtr h,IntPtr p);[DllImport("kernel32.dll")]public static extern uint GetCurrentThreadId();[DllImport("user32.dll")]public static extern bool AttachThreadInput(uint a,uint b,bool on);[DllImport("user32.dll")]public static extern bool BringWindowToTop(IntPtr h);[DllImport("user32.dll")]public static extern void keybd_event(byte v,byte s,uint f,UIntPtr e);
public static double Idle(){L l=new L();l.s=8;GetLastInputInfo(ref l);return (uint)(Environment.TickCount-(int)l.t)/1000.0;}
public static bool Front(IntPtr h){SetForegroundWindow(h);System.Threading.Thread.Sleep(150);if(GetForegroundWindow()!=h){uint t=GetWindowThreadProcessId(GetForegroundWindow(),IntPtr.Zero),m=GetCurrentThreadId();AttachThreadInput(m,t,true);BringWindowToTop(h);SetForegroundWindow(h);AttachThreadInput(m,t,false);System.Threading.Thread.Sleep(150);}return GetForegroundWindow()==h;}}'
$desk=Join-Path $PSScriptRoot 'desk.ps1'; $begin=Get-Date; function Say($text){ "{0,5:n0} s {1}" -f ((Get-Date)-$begin).TotalSeconds,$text }
$c=(& $desk count) -join ' '; Say $c; if($c -match 'desktops: 1$'){ Say ((& $desk new) -join ' ') }
$mine=[BS]::GetForegroundWindow(); $moved=[IntPtr]::Zero; $n=0; $press=0; $tries=0
for($i=0;$i -lt 2400;$i++){
 $p=Get-Process larp -EA SilentlyContinue | ? {$_.Path -like '*RealCarBodies*'} | Select -First 1
 if(!$p){ if($i -lt 240){Start-Sleep -m 500;continue}; Say 'game closed'; exit 1 }
 $h=$p.MainWindowHandle; $f=[BS]::GetForegroundWindow(); if($h -ne [IntPtr]::Zero -and $f -eq $h){ if([BS]::Front($mine)){Say 'gave the front back'} } elseif($f -ne [IntPtr]::Zero){$mine=$f}
 if($h -ne [IntPtr]::Zero -and $h -ne $moved){ $r=(& $desk move ([int64]$h) 2) -join ', '; Say "window: $r"; if($r -match 'moved' -or ++$tries -ge 6){$moved=$h; $tries=0} }
 $d=0; if($p.MainWindowTitle -match '(\d+) draws'){$d=[int]$matches[1]}; if($d -gt 500){ Say 'in the world'; exit 0 }
 if($d -ge 10 -and $d -le 11){$n++}else{$n=0}
 if($n -ge 8 -and $press -lt 4 -and [BS]::Idle() -ge 4){
  $mine=[BS]::GetForegroundWindow(); & $desk move ([int64]$h) 1 | Out-Null; $ok=[BS]::Front($h)
  if($ok){ Start-Sleep -m 600; [BS]::keybd_event(0xA0,0x2A,0,[UIntPtr]::Zero); Start-Sleep -m 400; [BS]::keybd_event(0xA0,0x2A,2,[UIntPtr]::Zero); $press++; Start-Sleep -m 100 }
  $b=[BS]::Front($mine); & $desk move ([int64]$h) 2 | Out-Null; Say "one key press ($press): game in front $ok, your window back $b"; $n=-12 }
 Start-Sleep -m 1000 }
Say 'not yet'; exit 1
