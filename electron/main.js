const { app, BrowserWindow, ipcMain } = require('electron');
const path = require('path');
const { spawn } = require('child_process');
const os = require('os');

// Keep a global reference to prevent garbage collection
let mainWindow;
let pythonProcess;

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1000,
    height: 800,
    minWidth: 600,  // Set minimum dimensions
    minHeight: 400,
    resizable: true, // Ensure window is resizable
    webPreferences: {
      nodeIntegration: false, // Security: Keep Node isolated from renderer
      contextIsolation: true, // Security: Enable context isolation
      enableRemoteModule: false, // Security: Disable remote module
      preload: path.join(__dirname, 'preload.js') // Use preload script
    },
    // Set background to match terminal-like appearance
    backgroundColor: '#282c34'
  });

  mainWindow.loadFile('index.html');
  
  // Open DevTools during development (uncomment when needed)
  // mainWindow.webContents.openDevTools();

  mainWindow.on('closed', () => {
    mainWindow = null;
    // Make sure to kill the Python process when the window closes
    if (pythonProcess) {
      // Different termination approach based on platform
      if (process.platform === 'win32') {
        spawn('taskkill', ['/pid', pythonProcess.pid, '/f', '/t']);
      } else {
        pythonProcess.kill();
      }
      pythonProcess = null;
    }
  });
}

app.whenReady().then(() => {
  createWindow();
  
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});

// Use ipcMain to handle events from the renderer process
ipcMain.on('start-python-cli', (event) => {
  const pythonExecutable = os.platform() === 'win32' ? 'python' : 'python3';
  const scriptPath = path.join(__dirname, '..', 'cb_agent.py');
  
  // Launch process with standard Node.js child_process
  pythonProcess = spawn(pythonExecutable, [scriptPath], {
    stdio: ['pipe', 'pipe', 'pipe']
  });
  
  // Send stdout to renderer
  pythonProcess.stdout.on('data', (data) => {
    mainWindow.webContents.send('terminal-output', data.toString());
  });
  
  // Send stderr to renderer
  pythonProcess.stderr.on('data', (data) => {
    mainWindow.webContents.send('terminal-output', data.toString());
  });
  
  // Handle process exit
  pythonProcess.on('exit', (code) => {
    mainWindow.webContents.send('terminal-output', `\r\nProcess exited with code ${code || 0}\r\n`);
  });
});

ipcMain.on('terminal-input', (event, data) => {
  if (pythonProcess && pythonProcess.stdin) {
    pythonProcess.stdin.write(data + '\n');
  }
}); 