const msgInput = document.getElementById('msgInput');
const chatMessages = document.getElementById('chatMessages');
const sendBtn = document.getElementById('sendBtn');

function autoResize(textarea) {
    textarea.style.height = 'auto';
    textarea.style.height = textarea.scrollHeight + 'px';
    if (textarea.value === '') {
        textarea.style.height = 'auto';
    }
}

function handleKey(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
    }
}

function scrollToBottom() {
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// Make sure it's scrolled to bottom on load
window.onload = scrollToBottom;

async function sendMessage() {
    const message = msgInput.value.trim();
    if (!message) return;

    // Remove welcome message if exists
    const welcomeMsg = document.querySelector('.welcome-msg');
    if (welcomeMsg) {
        welcomeMsg.remove();
    }

    // Add user message to UI
    appendUserMessage(message);
    
    // Clear input
    msgInput.value = '';
    autoResize(msgInput);
    msgInput.focus();

    // Show typing indicator
    const typingId = showTypingIndicator();

    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ message: message })
        });

        const data = await response.json();
        
        // Remove typing indicator
        removeTypingIndicator(typingId);

        if (response.ok) {
            appendBotMessage(data.response);
        } else {
            appendBotMessage("Sorry, there was an error processing your request.");
        }
    } catch (error) {
        console.error('Error:', error);
        removeTypingIndicator(typingId);
        appendBotMessage("Connection error. Please try again later.");
    }
}

function quickSend(message) {
    msgInput.value = message;
    autoResize(msgInput);
    sendMessage();
}

function appendUserMessage(message) {
    // Escape HTML in user message
    const escapedMessage = message.replace(/</g, "&lt;").replace(/>/g, "&gt;");
    const formattedMessage = escapedMessage.replace(/\n/g, "<br>");
    
    // Create the message row
    const row = document.createElement('div');
    row.className = 'msg-row user-row';
    
    // User avatar text (usually the first letter of username, but we'll just use a default 'U' since we don't have it easily in JS, or we can get it from the DOM)
    let userInitial = 'U';
    const avatarEl = document.querySelector('.user-badge .avatar');
    if (avatarEl) {
        userInitial = avatarEl.textContent.trim();
    }

    row.innerHTML = `
        <div class="bubble user-bubble">
            ${formattedMessage}
        </div>
        <div class="msg-avatar user-av">${userInitial}</div>
    `;
    
    chatMessages.appendChild(row);
    scrollToBottom();
}

function appendBotMessage(messageHtml) {
    const row = document.createElement('div');
    row.className = 'msg-row bot-row';
    
    row.innerHTML = `
        <div class="msg-avatar bot-av">✈</div>
        <div class="bubble bot-bubble">
            ${messageHtml}
        </div>
    `;
    
    chatMessages.appendChild(row);
    scrollToBottom();
}

function showTypingIndicator() {
    const id = 'typing-' + Date.now();
    const row = document.createElement('div');
    row.className = 'msg-row bot-row';
    row.id = id;
    
    row.innerHTML = `
        <div class="msg-avatar bot-av">✈</div>
        <div class="typing-indicator">
            <div class="typing-dot"></div>
            <div class="typing-dot"></div>
            <div class="typing-dot"></div>
        </div>
    `;
    
    chatMessages.appendChild(row);
    scrollToBottom();
    return id;
}

function removeTypingIndicator(id) {
    const el = document.getElementById(id);
    if (el) {
        el.remove();
    }
}

async function clearHistory() {
    if (!confirm("Are you sure you want to clear the chat history?")) return;
    
    try {
        const response = await fetch('/api/clear_history', {
            method: 'POST'
        });
        
        if (response.ok) {
            // Clear UI
            chatMessages.innerHTML = `
                <div class="welcome-msg">
                    <div class="welcome-icon">🗺️</div>
                    <h3>Plan your perfect trip!</h3>
                    <p>Try: <em>"Plan 2 days in Manali under ₹5000"</em></p>
                    <div class="welcome-chips">
                        <button onclick="quickSend('Plan 2 days in Varanasi under 5000')">🛕 Varanasi Plan</button>
                        <button onclick="quickSend('Best food in Tokyo')">🍣 Tokyo Food</button>
                        <button onclick="quickSend('Top places in Paris')">🗼 Paris Places</button>
                    </div>
                </div>
            `;
        }
    } catch (error) {
        console.error('Error clearing history:', error);
    }
}
