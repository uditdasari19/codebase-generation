// Initialize terminal with better color support
const term = new Terminal({
  cursorBlink: true,
  theme: {
    background: 'rgba(0, 0, 0, 0.5)',
    foreground: '#f0f0f0',
    cursor: '#ff6363',
    cursorAccent: '#1a1a1a',
    selection: 'rgba(255, 99, 99, 0.3)',
    black: '#1a1a1a',
    red: '#ff6363',
    green: '#63ff83',
    yellow: '#ffcb63',
    blue: '#6363ff',
    magenta: '#ff63ff',
    cyan: '#63ffff',
    white: '#f0f0f0',
    brightBlack: '#666666',
    brightRed: '#ff7a7a',
    brightGreen: '#7aff9a',
    brightYellow: '#ffd67a',
    brightBlue: '#7a7aff',
    brightMagenta: '#ff7aff',
    brightCyan: '#7affff',
    brightWhite: '#ffffff'
  },
  fontSize: 14,
  lineHeight: 1.2,
  fontFamily: 'JetBrains Mono, Menlo, Monaco, "Courier New", monospace',
  fontWeight: '400',
  letterSpacing: 0,
  allowTransparency: true,
  convertEol: true,
  rendererType: 'canvas',
  // Enable these options for better text rendering
  disableStdin: false,
  screenReaderMode: false,
  scrollback: 5000
});

// When the page loads
document.addEventListener('DOMContentLoaded', () => {
  // Open terminal and attach to DOM
  const terminalElement = document.getElementById('terminal');
  term.open(terminalElement);
  
  // Create notification element
  const notification = document.createElement('div');
  notification.className = 'notification';
  document.querySelector('.container').appendChild(notification);
  
  // Function to show notifications
  const showNotification = (message, duration = 3000) => {
    notification.textContent = message;
    notification.classList.add('show');
    
    setTimeout(() => {
      notification.classList.remove('show');
    }, duration);
  };
  
  // Make terminal responsive to window size changes
  const fitTerminal = () => {
    const charWidth = 9; // Approximate width of a character in pixels
    const charHeight = 17; // Approximate height of a character in pixels
    
    const cols = Math.floor(terminalElement.clientWidth / charWidth);
    const rows = Math.floor(terminalElement.clientHeight / charHeight);
    
    // Resize the terminal
    if (cols > 0 && rows > 0) {
      term.resize(cols, rows);
    }
  };
  
  // Initial fit with animation delay
  setTimeout(fitTerminal, 800);
  
  // Resize on window resize with debounce
  let resizeTimeout;
  window.addEventListener('resize', () => {
    clearTimeout(resizeTimeout);
    resizeTimeout = setTimeout(fitTerminal, 100);
  });
  
  // Start the Python CLI with animation
  setTimeout(() => {
    window.api.startPythonCLI();
    showNotification('Connected to CLI');
  }, 1000);
  
  // Enhanced terminal output processing
  window.api.receiveOutput((data) => {
    // Process ANSI color codes properly
    term.write(data);
    
    // Remove command executing animation when output is received
    terminalElement.classList.remove('command-executing');
  });
  
  // Set up input handling with animations
  const userInput = document.getElementById('user-input');
  const sendButton = document.getElementById('send-button');
  
  // Send button click handler with animations
  sendButton.addEventListener('click', () => {
    const input = userInput.value;
    if (input.trim()) {
      // Add button animation
      sendButton.classList.add('button-animation');
      setTimeout(() => {
        sendButton.classList.remove('button-animation');
      }, 400);
      
      // Add terminal executing animation
      terminalElement.classList.add('command-executing');
      
      // Send input to Python process
      window.api.sendInput(input + '\r');
      
      // Clear the input field with animation
      userInput.style.transition = 'all 0.3s cubic-bezier(0.16, 1, 0.3, 1)';
      userInput.style.opacity = '0.5';
      setTimeout(() => {
        userInput.value = '';
        userInput.style.opacity = '1';
        // Focus back on input for convenience
        userInput.focus();
      }, 150);
    }
  });
  
  // Handle Enter key in textarea (Shift+Enter for new line)
  userInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault(); // Prevent default to avoid newline
      sendButton.click(); // Trigger the send button
    }
  });
  
  // Clear terminal button with animation
  const clearButton = document.getElementById('clear-button');
  clearButton.addEventListener('click', () => {
    clearButton.classList.add('button-animation');
    setTimeout(() => {
      clearButton.classList.remove('button-animation');
    }, 400);
    
    // Fade out terminal content
    const xtermElement = document.querySelector('.xterm');
    xtermElement.style.opacity = '0';
    
    setTimeout(() => {
      term.clear();
      // Fade terminal back in
      xtermElement.style.opacity = '1';
    }, 300);
    
    showNotification('Terminal cleared');
  });
  
  // Help button with animation
  const helpButton = document.getElementById('help-button');
  helpButton.addEventListener('click', () => {
    helpButton.classList.add('button-animation');
    setTimeout(() => {
      helpButton.classList.remove('button-animation');
    }, 400);
    
    term.writeln('\r\n\x1b[1;31m=== Help Information ===\x1b[0m');
    term.writeln('\x1b[33mThis is a terminal interface for MODEL PLACEHOLDER CLI.\x1b[0m');
    term.writeln('\x1b[33mType your commands in the input box below and press Send or Enter.\x1b[0m');
    term.writeln('\x1b[33mUse Shift+Enter for a new line in the input box.\x1b[0m');
    term.writeln('\x1b[33mClick "Clear Terminal" to clear the terminal output.\x1b[0m\r\n');
    
    showNotification('Help information displayed');
  });
  
  // Update status indicator based on process state
  const updateStatus = (isConnected) => {
    const statusIndicator = document.querySelector('.status-indicator');
    const statusDot = document.querySelector('.status-dot');
    const statusText = document.querySelector('.status-indicator span');
    
    if (isConnected) {
      statusIndicator.classList.remove('disconnected');
      statusDot.style.backgroundColor = '#4caf50';
      statusText.textContent = 'Connected';
    } else {
      statusIndicator.classList.add('disconnected');
      statusDot.style.backgroundColor = '#ff6363';
      statusText.textContent = 'Disconnected';
      showNotification('Connection lost', 5000);
    }
  };
  
  // Set initial status
  updateStatus(true);
  
  // Simulate occasional connection status changes (for demo purposes)
  // In a real app, this would be triggered by actual connection events
  /*
  setInterval(() => {
    const isConnected = Math.random() > 0.8 ? false : true;
    updateStatus(isConnected);
    
    // Reconnect after a short delay if disconnected
    if (!isConnected) {
      setTimeout(() => updateStatus(true), 3000);
    }
  }, 15000);
  */
  
  // Add glass effect to terminal
  terminalElement.classList.add('glass-effect');
  
  // Focus on input when the app starts (with delay for animations)
  setTimeout(() => {
    userInput.focus();
  }, 1200);
}); 