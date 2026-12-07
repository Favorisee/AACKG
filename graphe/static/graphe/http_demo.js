/* Démonstration : fetch envoie une requête GET et affiche statut, type et début du corps. */
(function () {
    var form = document.getElementById("form-fetch");
    if (!form) { return; }
    form.addEventListener("submit", function (e) {
        e.preventDefault();
        var sortie = document.getElementById("reponse-fetch");
        var url = document.getElementById("url-fetch").value;
        sortie.textContent = "Requête GET " + url + " …";
        fetch(url, { redirect: "manual" }).then(function (r) {
            var statut = r.type === "opaqueredirect" ? "302 (redirection, non suivie)" : r.status + " " + r.statusText;
            return r.text().then(function (corps) {
                sortie.textContent = "GET " + url + "\n→ statut : " + statut +
                    "\n→ Content-Type : " + (r.headers.get("Content-Type") || "(masqué)") +
                    "\n→ début du corps :\n" + corps.slice(0, 400) + (corps.length > 400 ? "\n[…]" : "");
            });
        }).catch(function (err) { sortie.textContent = "Erreur : " + err.message; });
    });
})();
