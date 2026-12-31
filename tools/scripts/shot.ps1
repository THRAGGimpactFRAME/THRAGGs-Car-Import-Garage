# shot.ps1 <file.png> [x y w h] : picture of my test copy's window only (looks, touches nothing); optional crop
param([string]$file,[int]$x=0,[int]$y=0,[int]$w=0,[int]$h=0)
Add-Type -AssemblyName System.Drawing
Add-Type 'using System;using System.Runtime.InteropServices;public class Shot{[StructLayout(LayoutKind.Sequential)]public struct R{public int l,t,r,b;}[DllImport("user32.dll")]public static extern bool PrintWindow(IntPtr h,IntPtr dc,uint f);[DllImport("user32.dll")]public static extern bool GetWindowRect(IntPtr h,out R r);[DllImport("user32.dll")]public static extern bool SetProcessDPIAware();}'
[Shot]::SetProcessDPIAware() | Out-Null
$p=Get-Process larp | ? { $_.Path -like "*RealCarBodies*" } | Select -First 1; $r=New-Object Shot+R; [Shot]::GetWindowRect($p.MainWindowHandle,[ref]$r) | Out-Null
$b=New-Object Drawing.Bitmap ($r.r-$r.l),($r.b-$r.t); $g=[Drawing.Graphics]::FromImage($b); $dc=$g.GetHdc(); $ok=[Shot]::PrintWindow($p.MainWindowHandle,$dc,2); $g.ReleaseHdc($dc); $g.Dispose()
"$ok $($b.Width)x$($b.Height)"
if ($w) { $b=$b.Clone((New-Object Drawing.Rectangle $x,$y,$w,$h),$b.PixelFormat) }
$b.Save($file)
