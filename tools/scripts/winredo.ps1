# winredo.ps1 <window number> : minimizes a window and brings it back, so that it draws itself anew
param([long]$w)
Add-Type @"
using System;using System.Runtime.InteropServices;
public class S{[DllImport("user32.dll")]public static extern bool ShowWindow(IntPtr h,int c);}
"@
[void][S]::ShowWindow([IntPtr]$w,6); Start-Sleep -Milliseconds 700; [void][S]::ShowWindow([IntPtr]$w,9); Start-Sleep -Milliseconds 1500; "done"
