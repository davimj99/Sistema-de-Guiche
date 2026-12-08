(() => {
    const form = document.getElementById('chatForm');
    if (!form) return;
    const input = document.getElementById('chatInput');
    const messages = document.getElementById('messages');
    const sendButton = document.getElementById('sendButton');
    const historyList = document.getElementById('historyList');
    const agentCards = document.querySelectorAll('.agent-card');
    const agentSelection = document.getElementById('agentSelection');
    const roomState = document.getElementById('roomState');
    const activityLog = document.getElementById('activityLog');
    let selectedAgent = 'auto';
    const conversations = [{title: 'Conversa atual', html: messages.innerHTML}];
    let activeConversation = 0;

    function setRoomState(state, message, agentKey) {
        roomState.dataset.state = state;
        roomState.textContent = message;
        if (agentKey) document.querySelectorAll('.room-station').forEach(node => node.classList.toggle('active', node.dataset.roomAgent === agentKey));
        const item = document.createElement('li');
        item.dataset.state = state;
        item.textContent = message;
        activityLog.appendChild(item);
        while (activityLog.children.length > 8) activityLog.firstElementChild.remove();
    }

    function saveConversation() {
        conversations[activeConversation].html = messages.innerHTML;
        const firstQuestion = messages.querySelector('.user-message');
        if (firstQuestion) conversations[activeConversation].title = firstQuestion.textContent.slice(0, 34);
        historyList.replaceChildren();
        conversations.forEach((conversation, index) => {
            const item = document.createElement('button');
            item.type = 'button';
            item.className = 'ai-history-item' + (index === activeConversation ? ' active' : '');
            item.textContent = conversation.title;
            item.addEventListener('click', () => {
                conversations[activeConversation].html = messages.innerHTML;
                activeConversation = index;
                messages.innerHTML = conversations[index].html;
                saveConversation();
            });
            historyList.appendChild(item);
        });
    }

    function addUserMessage(text) {
        const bubble = document.createElement('div');
        bubble.className = 'user-message';
        bubble.textContent = text;
        messages.appendChild(bubble);
        saveConversation();
        messages.scrollTop = messages.scrollHeight;
    }

    function addError(text) {
        const article = document.createElement('article');
        article.className = 'ai-message';
        const avatar = document.createElement('div');
        avatar.className = 'message-avatar';
        avatar.textContent = '✦';
        const body = document.createElement('div');
        body.className = 'message-body';
        const meta = document.createElement('div');
        meta.className = 'message-meta';
        meta.textContent = 'AI Team ISCON';
        const error = document.createElement('p');
        error.className = 'ai-error';
        error.textContent = text;
        body.append(meta, error);
        article.append(avatar, body);
        messages.appendChild(article);
        saveConversation();
        messages.scrollTop = messages.scrollHeight;
    }

    function addAssistantAnswer(payload) {
        const article = document.createElement('article');
        article.className = 'ai-message';
        const avatar = document.createElement('div');
        avatar.className = 'message-avatar';
        avatar.textContent = '✦';
        const body = document.createElement('div');
        body.className = 'message-body';
        const meta = document.createElement('div');
        meta.className = 'message-meta';
        meta.textContent = payload.agent_label + ' · ' + payload.period;
        const answer = document.createElement('p');
        answer.textContent = payload.answer;
        const source = document.createElement('small');
        source.textContent = 'Fonte: ' + payload.source;
        body.append(meta, answer, source);
        (payload.individual_answers || []).forEach(item => {
            const detail = document.createElement('p');
            detail.className = 'individual-answer';
            detail.textContent = item.agent_label + ': ' + item.answer;
            body.appendChild(detail);
        });
        article.append(avatar, body);
        messages.appendChild(article);
        if (payload.limitations && payload.limitations.length) {
            const caveats = document.createElement('small');
            caveats.textContent = 'Limitações: ' + payload.limitations.join(' ');
            body.appendChild(caveats);
        }
        saveConversation();
        messages.scrollTop = messages.scrollHeight;
    }

    async function send(text) {
        const question = text.trim();
        if (!question) return;
        addUserMessage(question);
        setRoomState('recebendo', 'Recebendo solicitação');
        setRoomState('aguardando', 'Aguardando Ollama');
        input.value = '';
        sendButton.disabled = true;
        sendButton.querySelector('span').textContent = 'Enviando…';
        try {
            const csrf = form.querySelector('[name=csrfmiddlewaretoken]').value;
            const response = await fetch(form.dataset.endpoint, {
                method: 'POST',
                headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf},
                body: JSON.stringify({message: question, agent: selectedAgent}),
                credentials: 'same-origin'
            });
            const payload = await response.json();
            if (!response.ok) throw new Error(payload.mensagem || 'Não foi possível processar a pergunta agora.');
            (payload.events || []).forEach(event => {
                const matched = (payload.individual_answers || []).find(item => event.message.includes(item.agent_label));
                const key = matched ? matched.agent : payload.agent;
                setRoomState(event.state, event.message, key);
            });
            addAssistantAnswer(payload);
        } catch (error) {
            setRoomState('erro', error.message);
            addError(error.message || 'Falha de conexão. Tente novamente.');
        } finally {
            if (roomState.dataset.state === 'concluido' || roomState.dataset.state === 'erro') {
                document.querySelectorAll('.room-station').forEach(node => node.classList.remove('active'));
            }
            sendButton.disabled = false;
            sendButton.querySelector('span').textContent = 'Enviar';
            input.focus();
        }
    }

    form.addEventListener('submit', event => {
        event.preventDefault();
        send(input.value);
    });
    agentCards.forEach(card => card.addEventListener('click', () => {
        selectedAgent = card.dataset.agent;
        agentCards.forEach(option => {
            const selected = option === card;
            option.classList.toggle('selected', selected);
            option.setAttribute('aria-pressed', selected ? 'true' : 'false');
        });
        agentSelection.textContent = selectedAgent === 'auto'
            ? 'Modo automático selecionado: o coordenador encaminhará cada pergunta.'
            : 'Agente selecionado: ' + card.querySelector('strong').textContent;
    }));
    document.querySelectorAll('[data-question]').forEach(button => {
        button.addEventListener('click', () => send(button.dataset.question));
    });
    document.getElementById('newChat').addEventListener('click', () => {
        conversations[activeConversation].html = messages.innerHTML;
        const welcome = document.createElement('article');
        welcome.className = 'ai-message assistant-message';
        const body = document.createElement('div');
        body.className = 'message-body';
        body.textContent = 'Nova conversa. O provedor de IA ainda precisa ser configurado para responder perguntas.';
        welcome.appendChild(body);
        messages.replaceChildren(welcome);
        conversations.push({title: 'Nova conversa', html: messages.innerHTML});
        activeConversation = conversations.length - 1;
        saveConversation();
        input.focus();
    });
})();
