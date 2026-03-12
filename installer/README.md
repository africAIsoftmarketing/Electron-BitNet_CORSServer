# Electron-BitNet-CORS Installer Build Instructions

## Prerequisites

1. **Inno Setup** - Download and install from https://jrsoftware.org/isinfo.php
2. **Node.js** - Version 18 or higher
3. **Visual Studio Build Tools** (for building native modules if needed)

## Building the Electron App

1. Install dependencies:
   ```bash
   npm install
   ```

2. Build the Astro frontend:
   ```bash
   npm run build:astro
   ```

3. Compile the Electron main and preload scripts:
   ```bash
   npm run compile
   ```

4. Build the Windows distribution:
   ```bash
   npm run dist:windows-latest
   ```

   This will create the unpacked app in `dist/win-unpacked/`

## Building the Installer

1. Navigate to the installer directory
2. Open `electron-bitnet-cors.iss` in Inno Setup Compiler
3. Click "Compile" (Ctrl+F9)
4. The installer will be created in `installer/output/`

## Manual Build Steps

If you need to customize the build:

1. **Copy built files**: Ensure `dist/win-unpacked/` contains all app files
2. **Add icon**: Place `icon.ico` in the installer folder
3. **Visual C++ Redistributable**: If bitnet.cpp requires it, download from Microsoft and uncomment the relevant lines in the .iss script

## File Structure

```
installer/
├── electron-bitnet-cors.iss   # Inno Setup script
├── license.txt                 # License file shown during install
├── icon.ico                    # Application icon (add your own)
├── README.md                   # This file
└── output/                     # Generated installers
    └── Electron-BitNet-CORS-Setup-0.4.0.exe
```

## Installer Features

- Desktop shortcut (optional)
- Start menu entry
- Uninstaller
- Custom installation directory
- License agreement display
- Post-install launch option

## Customization

Edit `electron-bitnet-cors.iss` to:
- Change AppId (generate a new GUID for forks)
- Modify default installation path
- Add additional files
- Change compression settings
- Add more installation tasks

## Version Updates

When releasing a new version:
1. Update version in `package.json`
2. Update `#define MyAppVersion` in `.iss` file
3. Rebuild the app and installer
