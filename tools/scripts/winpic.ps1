# winpic.ps1 <window number> <png> : picture of one window, drawn by the window itself (nothing is clicked or moved)
param([long]$w,[string]$out)
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;using System.Runtime.InteropServices;
public class W{[DllImport("user32.dll")]public static extern bool PrintWindow(IntPtr h,IntPtr d,uint f);[DllImport("user32.dll")]public static extern bool GetWindowRect(IntPtr h,out R r);[DllImport("user32.dll")]public static extern bool RedrawWindow(IntPtr h,IntPtr a,IntPtr b,uint f);[DllImport("user32.dll")]public static extern IntPtr GetForegroundWindow();public struct R{public int l,t,r,b;}}
"@
$h=[IntPtr]$w; $r=New-Object W+R; [void][W]::GetWindowRect($h,[ref]$r); [void][W]::RedrawWindow($h,[IntPtr]::Zero,[IntPtr]::Zero,0x585); Start-Sleep -Milliseconds 400
$b=New-Object Drawing.Bitmap ($r.r-$r.l),($r.b-$r.t); $g=[Drawing.Graphics]::FromImage($b); $d=$g.GetHdc(); $ok=[W]::PrintWindow($h,$d,2); $g.ReleaseHdc($d); $b.Save($out); "$ok $($r.l) $($r.t) $($r.r) $($r.b) front: $([W]::GetForegroundWindow() -eq $h)"
