; Inno Setup Script for Electron-BitNet-CORS
; Version: 0.4.0
; This script creates a Windows installer for the Electron-BitNet-CORS application
;
; IMPORTANT: Before compiling this script, you must build the Electron app first!
; Run these commands in the project root:
;   npm install
;   npm run build:astro
;   npm run compile
;   npm run dist:windows-latest
;
; This will create the dist/win-unpacked/ folder containing the app files.

#define MyAppName "Electron-BitNet-CORS"
#define MyAppVersion "0.4.0"
#define MyAppPublisher "grctest"
#define MyAppURL "https://github.com/grctest/Electron-BitNet"
#define MyAppExeName "Electron-BitNet-CORS.exe"
#define MyAppDescription "Desktop client for Microsoft's BitNet LLM AI with HTTP API"

; UPDATE THIS PATH to match your build output location
; After running 'npm run dist:windows-latest', the app will be in dist/win-unpacked/
#define SourcePath "..\dist\win-unpacked"

[Setup]
; Basic installer information
AppId={{F8E9D4C2-3A1B-4E5F-9C8D-7B6A5E4F3D2C}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
; Output settings
OutputDir=output
OutputBaseFilename=Electron-BitNet-CORS-Setup-{#MyAppVersion}
; Compression settings
Compression=lzma2/ultra64
SolidCompression=yes
; Windows settings
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
; Visual settings - comment out if icon.ico doesn't exist
; SetupIconFile=icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
; License
LicenseFile=license.txt

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "quicklaunchicon"; Description: "{cm:CreateQuickLaunchIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked; OnlyBelowVersion: 6.1; Check: not IsAdminInstallMode

[Files]
; Main application files from electron-builder output
; Make sure dist/win-unpacked exists before compiling!
Source: "{#SourcePath}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; Visual C++ Redistributable (if needed)
; Source: "vcredist_x64.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{userappdata}\Microsoft\Internet Explorer\Quick Launch\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: quicklaunchicon

[Run]
; Install Visual C++ Redistributable if needed (uncomment if required)
; Filename: "{tmp}\vcredist_x64.exe"; Parameters: "/quiet /norestart"; StatusMsg: "Installing Visual C++ Redistributable..."; Flags: waituntilterminated
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\resources"
Type: filesandordirs; Name: "{app}\locales"

[Code]
// Check if Visual C++ Redistributable is installed (if needed for bitnet.cpp)
function VCRedistInstalled: Boolean;
var
  Version: String;
begin
  Result := RegQueryStringValue(HKLM, 'SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64', 'Version', Version);
end;

function InitializeSetup: Boolean;
begin
  Result := True;
  // Add any pre-installation checks here
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    // Post-installation tasks if needed
  end;
end;
