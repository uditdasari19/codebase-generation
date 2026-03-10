const { contextBridge, ipcRenderer } = require('electron');

// Expose protected methods that allow the renderer process to use
// the ipcRenderer without exposing the entire object
contextBridge.exposeInMainWorld(
  'api', {
    startPythonCLI: () => {
      ipcRenderer.send('start-python-cli');
    },
    sendInput: (data) => {
      ipcRenderer.send('terminal-input', data);
    },
    receiveOutput: (callback) => {
      // Remove any existing listeners to avoid memory leaks
      ipcRenderer.removeAllListeners('terminal-output');
      // Add new listener
      ipcRenderer.on('terminal-output', (event, data) => {
        callback(data);
      });
    }
  }
); 