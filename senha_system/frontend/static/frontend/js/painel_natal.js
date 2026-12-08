(() => {
    const mensagemEl = document.getElementById("mensagem-natal-painel");
    if (!mensagemEl) return;

    const mensagens = [
        "Boas Festas!",
        "Feliz Natal!",
        "A ISCON deseja um excelente fim de ano!",
        "Que seu Natal seja repleto de paz e alegria!",
        "Parabéns a toda equipe da Faculdade ISCON!",
        "A Faculdade ISCON deseja boas festas a todos!"
    ];

    let indice = 0;
    const reducaoDeMovimento = window.matchMedia("(prefers-reduced-motion: reduce)");

    window.setInterval(() => {
        mensagemEl.classList.add("trocando");

        window.setTimeout(() => {
            indice = (indice + 1) % mensagens.length;
            mensagemEl.textContent = mensagens[indice];
            mensagemEl.classList.remove("trocando");
        }, reducaoDeMovimento.matches ? 0 : 450);
    }, 5000);
})();
