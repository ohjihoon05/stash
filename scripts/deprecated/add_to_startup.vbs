Set WshShell = CreateObject("WScript.Shell")
Set oShellLink = WshShell.CreateShortcut(WshShell.SpecialFolders("Startup") & "\Stash Subtitle API.lnk")
oShellLink.TargetPath = "C:\Users\ohjh\stash\auto_start_subtitle_api.bat"
oShellLink.WorkingDirectory = "C:\Users\ohjh\stash"
oShellLink.WindowStyle = 7
oShellLink.Description = "Auto-start Stash Subtitle Generation API"
oShellLink.Save

WScript.Echo "Shortcut created in Startup folder!"
WScript.Echo "Subtitle API will now start automatically when you log in."
