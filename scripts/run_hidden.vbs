Option Explicit

Dim shell, args, scriptPath, cmd
Set args = WScript.Arguments
If args.Count < 1 Then
    WScript.Quit 1
End If

scriptPath = args(0)
cmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File """ & scriptPath & """"

Set shell = CreateObject("WScript.Shell")
shell.Run cmd, 0, False
