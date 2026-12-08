(() => {
    const mensagens = [
        "Boas Festas!",
        "Feliz Natal!",
        "A ISCON deseja um excelente fim de ano!",
        "Que seu Natal seja repleto de paz e alegria!",
        "A Faculdade ISCON deseja boas festas a todos!"
    ];
    const mensagem = document.getElementById("mensagem-natal-totem");

    if (!mensagem) return;

    let indice = 0;
    window.setInterval(() => {
        mensagem.classList.add("trocando");

        window.setTimeout(() => {
            indice = (indice + 1) % mensagens.length;
            mensagem.textContent = mensagens[indice];
            mensagem.classList.remove("trocando");
        }, 450);
    }, 5000);
})();
