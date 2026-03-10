# cb_agent.spec
import os
import glob
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

block_cipher = None

# Collect all files under codebase-generation/
data_files = [
    (f, f.replace("codebase-generation/", "")) 
    for f in glob.glob("codebase-generation/**/*", recursive=True) 
    if os.path.isfile(f)
]

# Add pyfiglet fonts
pyfiglet_data = collect_data_files('pyfiglet')
data_files.extend(pyfiglet_data)

a = Analysis(
    ['cb_agent.py'],  # Changed from 'codebase-generation/cb_agent.py'
    pathex=['.'],
    binaries=[],
    datas=data_files,
    hiddenimports=[
        *collect_submodules('codebase-generation'),
        *collect_submodules('pyfiglet'),
        'pyfiglet.fonts',
        'pydantic.deprecated',
        'pydantic.deprecated.decorator',
        'pydantic.json',
        'pydantic.dataclasses',
        'langchain_core',
        'langchain_anthropic'
    ],
    hookspath=['.'],  # Add the current directory to look for hook-pydantic.py
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
)

# Add the wireframe directory to the binary
wireframe_tree = Tree('./wireframe', prefix='wireframe')
a.datas += wireframe_tree

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='cb_agent',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True  # or False if you want to hide the terminal window on Windows
)
