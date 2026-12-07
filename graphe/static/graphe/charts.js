/* charts.js : petit composant de graphiques en SVG pur (aucune bibliothèque).

   GraphEco.dessiner(conteneur, chart, type) -> élément <svg>
   GraphEco.exporterPNG(svg, nom) / GraphEco.exporterSVG(svg, nom)
   GraphEco.telecharger(blob, nom)

   `chart` = { titre, colonne, source, categories: [...],
               series: [ {nom, valeurs: [...]}, ... ] }
   `type`  = barres | barres_h | camembert | courbe          (une série)
             groupees | groupees_h | empilees | empilees_h   (plusieurs séries : "cluster")

   Tout le style est en ATTRIBUTS (pas de CSS externe) : le SVG est donc autonome,
   et s'exporte tel quel en fichier .svg ou, via un <canvas>, en .png. */
(function (global) {
    "use strict";
    var NS = "http://www.w3.org/2000/svg";
    var POLICE = "Arial, Helvetica, sans-serif";
    var PALETTE = ["#003366", "#e0a526", "#3e8e41", "#c0392b", "#8e6bbf", "#16a085", "#d35400", "#7f8c8d"];
    var LARGEUR = 780;

    function el(nom, attrs, texte) {
        var e = document.createElementNS(NS, nom);
        for (var k in attrs) { e.setAttribute(k, attrs[k]); }
        if (texte !== undefined) { e.textContent = texte; }
        return e;
    }
    function texte(parent, x, y, contenu, opts) {
        opts = opts || {};
        var t = el("text", {
            x: x, y: y, "font-family": POLICE, "font-size": opts.taille || 11,
            fill: opts.couleur || "#333", "text-anchor": opts.ancre || "start",
            "font-weight": opts.gras ? "bold" : "normal"
        }, contenu);
        if (opts.rotation) { t.setAttribute("transform", "rotate(" + opts.rotation + " " + x + " " + y + ")"); }
        parent.appendChild(t);
        return t;
    }
    function tronque(s, n) { s = String(s); return s.length > n ? s.slice(0, n - 1) + "…" : s; }
    function fmt(n) { return Number.isInteger(n) ? String(n) : n.toFixed(1); }

    // graduations « rondes » : renvoie {pas, haut}
    function graduations(max) {
        if (max <= 0) { return { pas: 1, haut: 1 }; }
        var brut = max / 5, p = Math.pow(10, Math.floor(Math.log10(brut))), m = brut / p;
        var pas = (m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10) * p;
        return { pas: pas, haut: Math.ceil(max / pas) * pas };
    }

    function creerSvg(h, chart) {
        var svg = el("svg", {
            xmlns: NS, viewBox: "0 0 " + LARGEUR + " " + h, width: LARGEUR, height: h,
            role: "img", "aria-label": chart.titre || "Graphique"
        });
        svg.appendChild(el("rect", { x: 0, y: 0, width: LARGEUR, height: h, fill: "#ffffff" }));
        texte(svg, LARGEUR / 2, 24, chart.titre || "", { taille: 15, gras: true, ancre: "middle", couleur: "#003366" });
        if (chart.source) {
            texte(svg, LARGEUR - 10, h - 8, "Source : " + chart.source, { taille: 9, ancre: "end", couleur: "#777" });
        }
        return svg;
    }

    function legende(svg, series, y) {
        if (series.length < 2) { return; }
        var x = 60;
        series.forEach(function (s, i) {
            svg.appendChild(el("rect", { x: x, y: y - 9, width: 11, height: 11, fill: PALETTE[i % PALETTE.length] }));
            texte(svg, x + 16, y, s.nom, { taille: 11 });
            x += 16 + s.nom.length * 6.3 + 22;
        });
    }

    // ------------------------------------------------------------------ barres verticales
    function barresV(chart, empile) {
        var cats = chart.categories, series = chart.series, n = cats.length;
        var h = 420, g = 62, d = 20, hautPlot = 420 - 60 - 120, larg = LARGEUR - g - d;
        var svg = creerSvg(h, chart);
        legende(svg, series, 46);
        var haut = 0;
        cats.forEach(function (_, i) {
            var v = empile ? series.reduce(function (a, s) { return a + s.valeurs[i]; }, 0)
                           : Math.max.apply(null, series.map(function (s) { return s.valeurs[i]; }));
            haut = Math.max(haut, v);
        });
        var gr = graduations(haut), y0 = 60 + hautPlot;
        for (var v = 0; v <= gr.haut + 1e-9; v += gr.pas) {
            var y = y0 - hautPlot * v / gr.haut;
            svg.appendChild(el("line", { x1: g, x2: g + larg, y1: y, y2: y, stroke: "#e3e3e3" }));
            texte(svg, g - 6, y + 4, fmt(v), { ancre: "end", couleur: "#555" });
        }
        svg.appendChild(el("line", { x1: g, x2: g, y1: 60, y2: y0, stroke: "#999" }));
        svg.appendChild(el("line", { x1: g, x2: g + larg, y1: y0, y2: y0, stroke: "#999" }));
        texte(svg, 14, 60 + hautPlot / 2, "Effectif", { ancre: "middle", rotation: -90, couleur: "#555" });
        var bande = larg / n, k = series.length;
        cats.forEach(function (c, i) {
            var x = g + i * bande, utile = bande * 0.78, deb = x + (bande - utile) / 2, cumul = 0;
            series.forEach(function (s, j) {
                var val = s.valeurs[i], hh = hautPlot * val / gr.haut, bx, by;
                if (empile) { bx = deb; by = y0 - hautPlot * (cumul + val) / gr.haut; cumul += val; }
                else { bx = deb + j * utile / k; by = y0 - hh; }
                var largeur = empile ? utile : utile / k - (k > 1 ? 1 : 0);
                if (val > 0) {
                    var r = el("rect", { x: bx, y: by, width: Math.max(largeur, 1), height: hh,
                                         fill: PALETTE[(series.length === 1 ? 0 : j) % PALETTE.length] });
                    r.appendChild(el("title", {}, c + (k > 1 ? " — " + s.nom : "") + " : " + val));
                    svg.appendChild(r);
                    if (!empile && k === 1 && bande >= 26) {
                        texte(svg, bx + largeur / 2, by - 4, val, { ancre: "middle", taille: 10, couleur: "#333" });
                    }
                }
            });
            var lx = x + bande / 2;
            if (bande >= 70) { texte(svg, lx, y0 + 16, tronque(c, Math.floor(bande / 6)), { ancre: "middle" }); }
            else { texte(svg, lx + 4, y0 + 14, tronque(c, 20), { ancre: "end", rotation: -40 }); }
        });
        return svg;
    }

    // ------------------------------------------------------------------ barres horizontales
    function barresH(chart, empile) {
        var cats = chart.categories, series = chart.series, n = cats.length, k = series.length;
        var plusLong = cats.reduce(function (a, c) { return Math.max(a, Math.min(c.length, 34)); }, 0);
        var g = Math.max(90, plusLong * 6.4 + 14), d = 40, larg = LARGEUR - g - d;
        var ligne = empile ? 24 : Math.max(22, k * 13 + 8), haut0 = 64, bas = 44;
        var h = haut0 + n * ligne + bas;
        var svg = creerSvg(h, chart);
        legende(svg, series, 46);
        var max = 0;
        cats.forEach(function (_, i) {
            var v = empile ? series.reduce(function (a, s) { return a + s.valeurs[i]; }, 0)
                           : Math.max.apply(null, series.map(function (s) { return s.valeurs[i]; }));
            max = Math.max(max, v);
        });
        var gr = graduations(max), y1 = haut0 + n * ligne;
        for (var v = 0; v <= gr.haut + 1e-9; v += gr.pas) {
            var x = g + larg * v / gr.haut;
            svg.appendChild(el("line", { x1: x, x2: x, y1: haut0, y2: y1, stroke: "#e3e3e3" }));
            texte(svg, x, y1 + 16, fmt(v), { ancre: "middle", couleur: "#555" });
        }
        texte(svg, g + larg / 2, y1 + 32, "Effectif", { ancre: "middle", couleur: "#555" });
        svg.appendChild(el("line", { x1: g, x2: g, y1: haut0, y2: y1, stroke: "#999" }));
        cats.forEach(function (c, i) {
            var y = haut0 + i * ligne, utile = ligne * 0.78, deb = y + (ligne - utile) / 2, cumul = 0;
            texte(svg, g - 6, y + ligne / 2 + 4, tronque(c, 34), { ancre: "end" });
            series.forEach(function (s, j) {
                var val = s.valeurs[i], w = larg * val / gr.haut, bx, by, bh;
                if (empile) { bx = g + larg * cumul / gr.haut; cumul += val; by = deb; bh = utile; }
                else { bx = g; by = deb + j * utile / k; bh = utile / k - (k > 1 ? 1 : 0); }
                if (val > 0) {
                    var r = el("rect", { x: bx, y: by, width: Math.max(w, 1), height: Math.max(bh, 1),
                                         fill: PALETTE[(k === 1 ? 0 : j) % PALETTE.length] });
                    r.appendChild(el("title", {}, c + (k > 1 ? " — " + s.nom : "") + " : " + val));
                    svg.appendChild(r);
                    if (!empile) { texte(svg, bx + w + 4, by + bh / 2 + 4, val, { taille: 10 }); }
                }
            });
            if (empile) {
                var tot = series.reduce(function (a, s) { return a + s.valeurs[i]; }, 0);
                texte(svg, g + larg * tot / gr.haut + 4, y + ligne / 2 + 4, tot, { taille: 10 });
            }
        });
        return svg;
    }

    // ------------------------------------------------------------------ camembert (une série)
    function camembert(chart) {
        var vals = chart.series[0].valeurs.slice(), cats = chart.categories.slice();
        var paires = cats.map(function (c, i) { return [c, vals[i]]; }).filter(function (p) { return p[1] > 0; });
        if (paires.length > 8) {            // au-delà de 8 parts : on regroupe le reste
            var reste = paires.slice(7).reduce(function (a, p) { return a + p[1]; }, 0);
            paires = paires.slice(0, 7).concat([["Autres (" + (paires.length - 7) + ")", reste]]);
        }
        var total = paires.reduce(function (a, p) { return a + p[1]; }, 0);
        var h = 430, cx = 250, cy = 235, r = 150;
        var svg = creerSvg(h, chart), angle = -Math.PI / 2;
        paires.forEach(function (p, i) {
            var part = p[1] / total, a2 = angle + part * 2 * Math.PI, c = PALETTE[i % PALETTE.length], forme;
            if (part >= 0.9999) { forme = el("circle", { cx: cx, cy: cy, r: r, fill: c }); }
            else {
                var x1 = cx + r * Math.cos(angle), y1 = cy + r * Math.sin(angle),
                    x2 = cx + r * Math.cos(a2), y2 = cy + r * Math.sin(a2);
                forme = el("path", { d: "M" + cx + "," + cy + " L" + x1 + "," + y1 + " A" + r + "," + r +
                    " 0 " + (part > 0.5 ? 1 : 0) + " 1 " + x2 + "," + y2 + " Z", fill: c,
                    stroke: "#fff", "stroke-width": 2 });
            }
            forme.appendChild(el("title", {}, p[0] + " : " + p[1] + " (" + (100 * part).toFixed(1) + " %)"));
            svg.appendChild(forme);
            if (part >= 0.06) {
                var m = angle + part * Math.PI;
                texte(svg, cx + r * 0.65 * Math.cos(m), cy + r * 0.65 * Math.sin(m) + 4,
                      (100 * part).toFixed(0) + " %", { ancre: "middle", couleur: "#fff", gras: true });
            }
            var ly = 90 + i * 28;
            svg.appendChild(el("rect", { x: 450, y: ly - 11, width: 13, height: 13, fill: c }));
            texte(svg, 470, ly, tronque(p[0], 30) + " : " + p[1], { taille: 12 });
            angle = a2;
        });
        return svg;
    }

    // ------------------------------------------------------------------ courbe (une série)
    function courbe(chart) {
        var cats = chart.categories, vals = chart.series[0].valeurs, n = cats.length;
        var h = 420, g = 62, d = 24, hautPlot = 240, larg = LARGEUR - g - d;
        var svg = creerSvg(h, chart), gr = graduations(Math.max.apply(null, vals)), y0 = 60 + hautPlot;
        for (var v = 0; v <= gr.haut + 1e-9; v += gr.pas) {
            var y = y0 - hautPlot * v / gr.haut;
            svg.appendChild(el("line", { x1: g, x2: g + larg, y1: y, y2: y, stroke: "#e3e3e3" }));
            texte(svg, g - 6, y + 4, fmt(v), { ancre: "end", couleur: "#555" });
        }
        svg.appendChild(el("line", { x1: g, x2: g, y1: 60, y2: y0, stroke: "#999" }));
        svg.appendChild(el("line", { x1: g, x2: g + larg, y1: y0, y2: y0, stroke: "#999" }));
        var pas = n > 1 ? larg / (n - 1) : 0, pts = [];
        vals.forEach(function (val, i) { pts.push([g + (n > 1 ? i * pas : larg / 2), y0 - hautPlot * val / gr.haut]); });
        svg.appendChild(el("polyline", { points: pts.map(function (p) { return p.join(","); }).join(" "),
                                         fill: "none", stroke: PALETTE[0], "stroke-width": 2.5 }));
        pts.forEach(function (p, i) {
            var c = el("circle", { cx: p[0], cy: p[1], r: 4, fill: PALETTE[0] });
            c.appendChild(el("title", {}, cats[i] + " : " + vals[i]));
            svg.appendChild(c);
            texte(svg, p[0] + 4, y0 + 14, tronque(cats[i], 20), { ancre: "end", rotation: -40 });
        });
        return svg;
    }

    function dessiner(conteneur, chart, type) {
        var svg;
        if (!chart.categories.length) {
            svg = creerSvg(120, chart);
            texte(svg, LARGEUR / 2, 70, "Aucune donnée à représenter.", { ancre: "middle" });
        } else if (type === "camembert" && chart.series.length === 1) { svg = camembert(chart); }
        else if (type === "courbe" && chart.series.length === 1) { svg = courbe(chart); }
        else if (type === "barres_h" || type === "groupees_h") { svg = barresH(chart, false); }
        else if (type === "empilees_h") { svg = barresH(chart, true); }
        else if (type === "empilees") { svg = barresV(chart, true); }
        else { svg = barresV(chart, false); }
        svg.setAttribute("class", "graphique-svg");
        conteneur.innerHTML = "";
        conteneur.appendChild(svg);
        return svg;
    }

    // ------------------------------------------------------------------ exports
    function telecharger(blob, nom) {
        var a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = nom;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000);
    }
    function serialiser(svg) {
        var copie = svg.cloneNode(true);
        copie.removeAttribute("class");
        return '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(copie);
    }
    function exporterSVG(svg, nom) {
        telecharger(new Blob([serialiser(svg)], { type: "image/svg+xml;charset=utf-8" }), nom + ".svg");
    }
    function exporterPNG(svg, nom, echelle) {
        echelle = echelle || 2;               // 2 = image deux fois plus nette
        var l = parseInt(svg.getAttribute("width"), 10), h = parseInt(svg.getAttribute("height"), 10);
        var img = new Image();
        var url = URL.createObjectURL(new Blob([serialiser(svg)], { type: "image/svg+xml;charset=utf-8" }));
        img.onload = function () {
            var canvas = document.createElement("canvas");
            canvas.width = l * echelle;
            canvas.height = h * echelle;
            var ctx = canvas.getContext("2d");
            ctx.fillStyle = "#ffffff";
            ctx.fillRect(0, 0, canvas.width, canvas.height);
            ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
            URL.revokeObjectURL(url);
            canvas.toBlob(function (blob) { telecharger(blob, nom + ".png"); }, "image/png");
        };
        img.src = url;
    }

    global.GraphEco = { dessiner: dessiner, exporterPNG: exporterPNG, exporterSVG: exporterSVG,
                        telecharger: telecharger, PALETTE: PALETTE };
})(window);
