#!/usr/bin/env python3
"""Fabrique la page du radar : les chiffres viennent de la mesure, les textes viennent du fichier d'analyse.

  page.py                                  la dernière mesure + son analyse (radar/donnees/AAAA-MM-JJ-analyse.json)
  page.py --mesure radar/donnees/2026-12-26-VIDEOID.json     la page d'une seule vidéo

Options : --dossier radar   --sans-ouvrir (ne pas ouvrir la page dans le navigateur)
"""
import argparse, base64, datetime as dt, html, json, os, pathlib, re, sys, webbrowser

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from radar import ICI, Souci, compter_pareil, dernier, fois, fr, mots_des_titres, plat  # noqa: E402

MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
VITESSE = 2.8          # mots par seconde quand on parle face caméra


def e(t):
    return html.escape(str(t or ""), quote=True)


def insecables(page):
    """Un guillemet ou un signe double ne part jamais seul à la ligne."""
    return re.sub(r" (?=[»:;?!](?:[\s<]|$))", "\u202f", page.replace("« ", "«\u202f"))


def riche(t):
    """Texte de l'analyse : échappé, avec [À COMPLÉTER : …] surligné."""
    return re.sub(r"(\[À COMPLÉTER[^\]]*\])", r"<mark>\1</mark>", e(t))


def jour(iso):
    if not iso:
        return ""
    a, m, j = iso.split("-")
    return f"{int(j)}{'er' if int(j) == 1 else ''} {MOIS[int(m) - 1]}" + ("" if int(a) == dt.date.today().year else f" {a}")


def donnee(dossier, chemin):
    f = dossier / chemin
    if not f.exists():
        return ""
    return f"data:image/{'webp' if f.suffix == '.webp' else 'jpeg'};base64," + base64.b64encode(f.read_bytes()).decode()


def mots_de(t):
    return re.findall(r"\w+", plat(t))


def copie(version, source, taille=8):
    """Une suite de 8 mots identiques à l'original : c'est de la copie."""
    a, b = mots_de(version), mots_de(source)
    vus = {tuple(b[i:i + taille]) for i in range(len(b) - taille + 1)}
    for i in range(len(a) - taille + 1):
        if tuple(a[i:i + taille]) in vus:
            return " ".join(a[i:i + taille])
    return None


def paroles(ver):
    return " ".join(k.get("dis") or "" for k in ver.get("script") or [])


def controler(r, an):
    """Ce qui manque ou cloche dans l'analyse, dit en clair pour être corrigé tout de suite."""
    ids = {v["id"]: v for v in r["pepites"]}
    tous = {v["id"] for c in r["comptes"] for v in c["videos"]} | set(ids)
    fautes, rappels = [], []
    if an.get("commence") not in ids:
        fautes.append("« commence » doit être l'id d'une vidéo du radar")
    comprise = lambda v: bool(v.get("texte") or len(v.get("images") or []) >= 3 or an.get("videos", {}).get(v["id"], {}).get("vu"))
    if an.get("commence") in ids and not comprise(ids[an["commence"]]):
        fautes.append(f"{an['commence']} : on ne commence pas par une vidéo devinée sur une seule image. Regarde-la et remplis « vu », ou commence par une autre")
    for i in an.get("videos", {}):
        if i not in ids:
            fautes.append(f"id inconnu : {i}")
    for i, v in ids.items():
        x = an.get("videos", {}).get(i)
        if not x:
            fautes.append(f"{i} : pas d'analyse (ou alors {{\"ecartee\": \"la raison\"}})")
            continue
        if x.get("ecartee"):
            if i == an.get("commence"):
                fautes.append(f"{i} : on ne peut pas commencer par une vidéo écartée")
            continue
        ver = x.get("version") or {}
        for cle in ("pourquoi", "titre_fr"):
            if not x.get(cle):
                fautes.append(f"{i} : « {cle} » manque")
        for cle in ("ecran", "script", "legende", "tourner"):
            if not ver.get(cle):
                fautes.append(f"{i} : version → « {cle} » manque")
        if not all(isinstance(k, dict) and k.get("filme") for k in ver.get("script") or []) or not isinstance(ver.get("script") or [], list):
            fautes.append(f"{i} : version → « script » est une liste de {{\"filme\": …, \"dis\": …}}, « filme » toujours rempli")
            continue
        source = " ".join(t for _, t in v.get("texte") or []) + " | " + v["titre"] + " | " + str(x.get("texte_image") or "")
        c = copie(paroles(ver), source) or copie(ver.get("ecran"), source, 6) or copie(ver.get("legende"), source, 6)
        if c:
            fautes.append(f"{i} : trop proche de l'original (« {c} »). On garde la mécanique, on réécrit les mots")
        for k in x.get("meme_mecanique") or []:
            if k not in tous:
                fautes.append(f"{i} : meme_mecanique → id inconnu : {k}")
        chiffres = sorted(set(re.findall(r"\d[\d  .,]*\d|\d", paroles(ver) + " " + str(ver.get("ecran")))))
        if chiffres:
            rappels.append(f"{i} : chiffres dits dans ta version : {', '.join(chiffres)}. Chacun doit être vrai pour cette personne")
    mots = (an.get("piege") or {}).get("mots")
    if mots:
        p, general = compter_pareil(r, mots), mots_des_titres(r)[0]
        if p["n"] < 20 or p["haut"] / p["n"] > general * 0.75:
            fautes.append(f"piege : {p['haut']} sur {p['n']}, contre {general:.0%} en général. Ce n'est pas un piège prouvé : enlève-le")
    return fautes, rappels


def preuve(r, v, x):
    """Le niveau de preuve est calculé, jamais décidé à la main."""
    par_id = {k["id"]: (k, c) for c in r["comptes"] if c["habitude"] is not None for k in c["videos"]}
    memes = [par_id[k] for k in dict.fromkeys(x.get("meme_mecanique") or []) if k != v["id"] and k in par_id]
    ok = [(k, c) for k, c in memes if (k["multiple"] or 0) >= 3]
    chez = {c["id"] for _, c in ok} | {v["compte"]}
    if len(ok) >= 2 and len(chez) >= 2:
        titre, classe = f"Solide : {len(ok) + 1} vidéos avec cette recette ont décollé, chez {len(chez)} comptes", "solide"
    elif ok:
        titre, classe = f"À tester : {len(ok) + 1} vidéos avec cette recette ont décollé{' chez le même compte' if len(chez) == 1 else ''}", "tester"
    else:
        titre, classe = "Une piste : un seul pic, ça peut être de la chance", "piste"
    L = [f"<li><b>{fois(k['multiple'])}</b> {e(c['id'])} : {e(k['titre'][:90])}</li>" for k, c in ok[:4]]
    if ok:
        L.append("<li>Le rapprochement est fait par Claude, à toi d'en juger.</li>")
    phrase = ""
    if x.get("mots"):
        p = compter_pareil(r, x["mots"], sauf=v["id"])
        noms = ", ".join(f"« {e(m)} »" for m in x["mots"][:3])
        if p["n"] >= 5:
            pl = "s" if p["n"] > 1 else ""
            noms = " ou ".join(f"« {e(m)} »" for m in x["mots"][:3])
            phrase = (f"{p['n']} autre{pl} vidéo{pl} mesurée{pl} avec {noms} dans le titre : {p['haut']} au moins 3 fois mieux que d'habitude, "
                      f"{p['bas']} moins bien.")
        else:
            phrase = f"Trop peu d'autres vidéos parlent de {noms} pour vérifier."
    return titre, classe, ("<ul>" + "".join(L) + "</ul>" if L else "") + (f"<p>{phrase}</p>" if phrase else "")


def barre(v):
    p = max(0.35, 100 * v["habitude"] / max(v["vues"], 1)) if v["habitude"] is not None else None
    if p is None:
        return f'<p class="vues"><b>{fr(v["vues"])}</b> vues</p>'
    return (f'<div class="barres"><span>D\'habitude</span><i style="width:{min(p, 100):.2f}%"></i><b>{fr(v["habitude"])}</b>'
            f'<span>Celle-là</span><i class="haut" style="width:100%"></i><b>{fr(v["vues"])} vues</b></div>')


def debut_dit(v):
    L = [t for s, t in v.get("texte") or [] if s < 5.5]
    return " ".join(L)


def carte(r, an, v, dossier, premiere):
    x = an["videos"][v["id"]]
    ver = x["version"]
    images = [donnee(dossier, c) for c in v["images"]]
    images = [i for i in images if i]
    petites = "".join(f'<img src="{i}" alt="">' for i in images[1:])
    visuel = (f'<div class="visuel"><a href="{e(v["url"])}" target="_blank" rel="noopener">'
              + (f'<img class="grande" src="{images[0]}" alt="Première image de la vidéo">' if images else '<span class="vide">Voir la vidéo</span>')
              + "</a>" + (f'<div class="bande">{petites}</div>' if petites else "") + "</div>")
    details = [e(v["compte"]), f"{fr(v['abonnes'])} abonnés" if v.get("abonnes") else "", "YouTube" if v["reseau"] == "youtube" else "TikTok",
               jour(v.get("date")), f"{round(v['duree'])} s" if v.get("duree") else ""]
    dit = debut_dit(v)
    titre_preuve, classe, corps = preuve(r, v, x)
    dits = [k["dis"] for k in ver["script"] if k.get("dis")]
    mots = len(mots_de(" ".join(dits)))
    duree = f"environ {max(5, round(mots / VITESSE / 5) * 5)} s à l'oral" if mots > 12 else "sans parler"
    texte = "\n".join([f"À L'ÉCRAN : {ver['ecran']}", ""] + [f"[{k['filme']}]\n{k.get('dis') or '(rien à dire)'}\n" for k in ver["script"]]
                      + [f"LÉGENDE : {ver['legende']}"])
    plans = "".join(f'<tr><td>{riche(k["filme"])}</td><td>{riche(k.get("dis")) or "—"}</td></tr>' for k in ver["script"])
    version = f"""
      <div class="version">
        <div class="tete"><h3>Ta version</h3><span>{duree}</span><button type="button" data-copie>Copier le texte</button></div>
        <p class="ecran"><span>Écrit à l'écran dès la première seconde</span>{riche(ver['ecran'])}</p>
        <table class="plans"><thead><tr><th>Tu filmes</th><th>Tu dis</th></tr></thead><tbody>{plans}</tbody></table>
        <p class="plan"><b>Légende</b> {riche(ver['legende'])}</p>
        <p class="plan"><b>Pour la tourner</b> {riche(ver['tourner'])}</p>
        <textarea hidden>{e(texte)}</textarea>
      </div>"""
    if not premiere:
        version = f'<details><summary>« {riche(ver["ecran"])} »<span>Voir ta version</span></summary>{version}</details>'
    return f"""
  <article class="{'une' if premiere else ''}">
    {visuel}
    <div class="corps">
      <p class="fois">{fois(v['multiple'])}</p>
      <h2>{e(x.get('titre_fr') or v['titre'][:140])}</h2>
      <p class="qui">{' · '.join(d for d in details if d)} · <a href="{e(v['url'])}" target="_blank" rel="noopener">Voir la vidéo</a></p>
      {barre(v)}
      {f'<p class="dit"><span>Ses premiers mots</span>« {e(dit)}… »</p>' if dit else ('<p class="alerte">Paroles non lues, ou vidéo muette : l’analyse part de l’image, du titre et des chiffres.</p>' if not v.get('texte') and not x.get('vu') else '<p class="alerte">Vue en images, sans le son : écoute-la avant de tourner.</p>' if not v.get('texte') else '')}
      {f'<p class="alerte">Attention : {e(v["alerte"])}.</p>' if v.get('alerte') else ''}
      <h3>Pourquoi ça a marché</h3>
      <p>{riche(x['pourquoi'])}</p>
      <div class="preuve {classe}"><b>{titre_preuve}</b>{corps}</div>
    </div>
    {version}
  </article>"""


CSS = """
@font-face{font-family:Anton;src:url(data:font/woff2;base64,@@ANTON@@) format("woff2")}
:root{--encre:#14110F;--creme:#F3EDE3;--papier:#FBF8F2;--bleu:#2F6BEA;--vert:#137A4B;--gris:#6B635A;--trait:#DDD3C4;color-scheme:light}
*{box-sizing:border-box}
body{margin:0;background:var(--creme);color:var(--encre);font:17px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
 background-image:linear-gradient(#0000000a 1px,transparent 1px),linear-gradient(90deg,#0000000a 1px,transparent 1px);background-size:39px 39px}
main{max-width:1000px;margin:0 auto;padding:36px 20px 60px}
h1,.fois,h2,.version h3{font-family:Anton,Impact,sans-serif;font-weight:400;letter-spacing:.01em}
header p{margin:0}
.marque{display:flex;align-items:center;gap:10px;color:var(--gris);font-size:15px}
.marque svg{width:30px;height:30px;flex:none}
.balaye{transform-origin:15px 15px;animation:tour 4s linear infinite}
@keyframes tour{to{transform:rotate(360deg)}}
@media (prefers-reduced-motion:reduce){.balaye{animation:none}}
h1{font-size:clamp(42px,8.5vw,84px);line-height:1.08;margin:22px 0 22px;text-wrap:balance}
h1 span{display:inline-block;background:var(--bleu);color:#fff;padding:.02em .2em .06em;transform:rotate(-2deg)}
.semaine{font-size:20px;line-height:1.5;max-width:44em}
.piege{margin:26px 0 0;padding:16px 20px;background:var(--papier);border:1px solid var(--trait);border-radius:12px;max-width:46em}
.piege b{display:block}
.titre{font-size:15px;color:var(--gris);margin:56px 0 14px;display:flex;align-items:center;gap:14px}
.titre::after{content:"";flex:1;height:1px;background:var(--trait)}
article{display:grid;grid-template-columns:190px minmax(0,1fr);gap:0 28px;background:var(--papier);border:1px solid var(--trait);border-radius:16px;padding:24px;margin:0 0 22px}
article.une{grid-template-columns:270px minmax(0,1fr)}
.visuel img{display:block;width:100%;object-fit:cover;aspect-ratio:9/16;background:#ddd}
.grande{border-radius:10px}
.vide{display:grid;place-items:center;aspect-ratio:9/16;background:#e7decf;border-radius:10px}
.bande{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-top:6px}
.bande img{border-radius:6px}
.fois{font-size:64px;line-height:1;margin:0;color:var(--bleu)}
.une .fois{font-size:96px}
h2{font-size:25px;line-height:1.25;margin:10px 0 6px;text-wrap:balance;overflow-wrap:anywhere}
.une h2{font-size:32px}
h3{font-size:17px;margin:20px 0 4px}
article p{margin:0 0 8px;max-width:62ch}
.qui{color:var(--gris);font-size:15px}
a{color:inherit;text-underline-offset:3px}
.barres{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:6px 12px;align-items:center;margin:16px 0;font-size:15px}
.barres i{display:block;height:14px;background:var(--encre);border-radius:2px;min-width:2px}
.barres i.haut{background:var(--bleu)}
.barres b{font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap}
.dit{font-size:19px;line-height:1.45}
.dit span{display:block;font-size:15px;color:var(--gris)}
.alerte{background:#FFE9C7;padding:8px 12px;border-radius:8px;font-size:15px}
.preuve{margin-top:16px;padding:12px 16px;border-radius:10px;background:#EFE7DA;font-size:15px}
.preuve.solide{background:#DDF1E4}.preuve.solide b:first-child{color:var(--vert)}
.preuve ul{margin:6px 0 0;padding-left:18px}.preuve p{margin:6px 0 0}
.version{grid-column:1/-1;margin-top:22px;background:var(--encre);color:var(--creme);border-radius:12px;padding:22px 26px 24px}
.tete{display:flex;align-items:baseline;gap:8px 16px;flex-wrap:wrap}
.version h3{font-size:30px;margin:0}
.tete span{color:#BDB3A5;font-size:15px}
button{margin-left:auto;font:inherit;font-size:15px;font-weight:600;color:var(--encre);background:var(--creme);border:0;border-radius:8px;padding:9px 16px;cursor:pointer}
button:hover{background:#fff}
button:focus-visible,summary:focus-visible,a:focus-visible{outline:3px solid var(--bleu);outline-offset:2px}
.ecran{font-size:24px;line-height:1.35;margin:14px 0 6px;font-weight:600}.ecran span{display:block;font-size:15px;font-weight:400;color:#BDB3A5}
.version .plans{margin:12px 0 18px;font-size:16px}
.plans th,.plans td{white-space:normal;text-align:left;vertical-align:top;border-color:#3B342D;padding:11px 18px 11px 0}
.plans th{color:#BDB3A5;font-weight:400;font-size:15px}.plans td:first-child{width:40%;color:#CFC5B7}.plans td:last-child{font-size:18px;color:#fff}
.plan{font-size:16px;color:#E4DBCD}.plan b{color:#fff}.plan b::after{content:" : "}
mark{background:#FFD66B;color:var(--encre);padding:0 .25em;border-radius:3px}
details{grid-column:1/-1;margin-top:18px;border-top:1px solid var(--trait)}
summary{cursor:pointer;list-style:none;display:flex;gap:14px;align-items:baseline;justify-content:space-between;padding:16px 0 0;font-size:19px;line-height:1.4}
summary::-webkit-details-marker{display:none}
summary span{flex:none;font-size:15px;font-weight:600;color:var(--bleu);text-decoration:underline;text-underline-offset:3px}
.reste{margin:34px 0 0}.reste summary{display:block;border:0;padding:0;color:#6B6156;font-weight:400;text-decoration:underline;cursor:pointer}.ecartees li{margin:0 0 10px;max-width:70ch}
.table{overflow-x:auto;background:var(--papier);border:1px solid var(--trait);border-radius:12px}
table{border-collapse:collapse;width:100%;font-size:15px;font-variant-numeric:tabular-nums}
th,td{padding:10px 16px;text-align:right;white-space:nowrap;border-top:1px solid var(--trait)}
th{font-weight:600;color:var(--gris);border-top:0}
th:first-child,td:first-child{text-align:left}
footer{margin-top:44px;color:var(--gris);font-size:15px;max-width:66ch}
@media (max-width:720px){main{padding:24px 14px 48px}article,article.une{grid-template-columns:minmax(0,1fr);padding:16px}
 .visuel{display:grid;grid-template-columns:3fr 1fr;gap:6px;margin-bottom:16px;max-width:300px}.bande{grid-template-columns:1fr;margin:0;align-content:start}
 .fois,.une .fois{font-size:72px}.version{margin-inline:-4px;padding:18px}.ecran{font-size:21px}.plans thead{display:none}.plans tr,.plans td{display:block}.plans td{border:0;padding:0}.version .plans td:first-child{width:auto;border-top:1px solid #3B342D;padding-top:12px}.plans td:last-child{padding:3px 0 12px}summary{display:block}summary span{display:block;margin-top:6px}button{margin:6px 0 10px}}
@media print{body{background:#fff}details>*{display:block}button{display:none}}
"""

JS = """
document.querySelectorAll('[data-copie]').forEach(b=>b.addEventListener('click',async()=>{
 const t=b.closest('.version').querySelector('textarea');
 try{await navigator.clipboard.writeText(t.value)}catch(_){t.hidden=false;t.select();document.execCommand('copy');t.hidden=true}
 const a=b.textContent;b.textContent='Copié';setTimeout(()=>b.textContent=a,1600)}));
"""

ICONE = ('<svg viewBox="0 0 30 30" fill="none" aria-hidden="true"><circle cx="15" cy="15" r="13" stroke="#14110F" stroke-width="2"/>'
         '<circle cx="15" cy="15" r="7" stroke="#14110F" stroke-width="1.5" opacity=".45"/><path class="balaye" d="M15 15V2a13 13 0 0 1 11.3 6.5z" fill="#2F6BEA" opacity=".75"/>'
         '<circle cx="20" cy="10" r="2" fill="#14110F"/></svg>')


def fabriquer(r, an, dossier):
    par_id = {v["id"]: v for v in r["pepites"]}
    gardees = [v for v in r["pepites"] if not an["videos"][v["id"]].get("ecartee")]
    premiere = par_id[an["commence"]]
    autres = [v for v in gardees if v["id"] != premiere["id"]]
    lues = sum(len(c["videos"]) for c in r["comptes"])
    n = len(gardees)
    titre = (f"{fr(lues)} vidéos mesurées.<br><span>{n} à refaire.</span>" if n > 1 else f"{fr(lues)} vidéos mesurées.<br><span>Une à refaire.</span>")
    piege = ""
    if (an.get("piege") or {}).get("mots"):
        p = compter_pareil(r, an["piege"]["mots"])
        if p["n"]:
            piege = (f'<div class="piege"><b>{riche(an["piege"].get("phrase"))}</b>{p["n"]} vidéos mesurées ont {" ou ".join("« " + e(m) + " »" for m in an["piege"]["mots"][:3])} '
                     f'dans leur titre : {p["haut"] or "aucune"} à au moins 3 fois mieux que d\'habitude, {p["bas"]} moins bien que d\'habitude.</div>')
    ecartees = [v for v in r["pepites"] if v not in gardees]
    comptes = sorted((c for c in r["comptes"] if c["habitude"] is not None), key=lambda c: -max(v["multiple"] for v in c["videos"]))
    lignes = ""
    for c in comptes:
        m = max(c["videos"], key=lambda v: v["vues"])
        lignes += (f'<tr><td><a href="{e(c["url"])}" target="_blank" rel="noopener">{e(c["nom"])}</a></td><td>{len(c["videos"])}</td>'
                   f'<td>{fr(c["habitude"])}</td><td>{fr(m["vues"])}</td><td>{fois(m["multiple"])}</td></tr>')
    corps = f"""<main>
<header>
  <p class="marque">{ICONE}<span>Le radar du {jour(r['date'])} {dt.date.fromisoformat(r['date']).year if r['date'][:4] == str(dt.date.today().year) else ''} · {e(an.get('niche'))}</span></p>
  <h1>{titre}</h1>
  <p class="semaine">{riche(an.get('semaine'))}</p>
  {piege}
</header>
<p class="titre">Commence par celle-ci</p>
{carte(r, an, premiere, dossier, True)}
{'<p class="titre">Les autres</p>' if autres else ''}
{''.join(carte(r, an, v, dossier, False) for v in autres)}
{('<details class="reste"><summary>Celles que j’ai regardées et laissées</summary><ul class="ecartees">' + ''.join(f'<li><a href="{e(v["url"])}" target="_blank" rel="noopener">{e(v["titre"][:90])}</a> ({fois(v["multiple"])}). {riche(an["videos"][v["id"]]["ecartee"])}</li>' for v in ecartees) + '</ul></details>') if ecartees else ''}
<p class="titre">Les comptes lus</p>
<div class="table"><table><thead><tr><th>Compte</th><th>Vidéos</th><th>D'habitude</th><th>Record</th><th></th></tr></thead><tbody>{lignes}</tbody></table></div>
<footer>Vues publiques lues sur {" et ".join(sorted({"TikTok" if c["reseau"] == "tiktok" else "YouTube" for c in r["comptes"]}, reverse=True))} le {jour(r['date'])}. « D'habitude » : la vidéo du milieu de ses 30 dernières.
Une vidéo qui a marché ailleurs te donne de meilleures chances, jamais une garantie.<br>Fait avec le Radar, un skill gratuit de
<a href="https://www.instagram.com/rayan.systemes/" target="_blank" rel="noopener">@rayan.systemes</a>.</footer>
</main>"""
    anton = base64.b64encode((ICI / "assets" / "Anton.woff2").read_bytes()).decode()
    return (f'<!DOCTYPE html>\n<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Le radar du {jour(r["date"])}</title><style>{CSS.replace("@@ANTON@@", anton)}</style></head><body>{insecables(corps)}<script>{JS}</script></body></html>\n')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mesure")
    p.add_argument("--dossier", default="radar")
    p.add_argument("--sans-ouvrir", action="store_true")
    a = p.parse_args()
    dossier = pathlib.Path(a.dossier).resolve()
    try:
        mesure = pathlib.Path(a.mesure).resolve() if a.mesure else dernier(dossier)
        analyse = mesure.with_name(mesure.stem + "-analyse.json")
        if not analyse.exists():
            raise Souci(f"Il manque l'analyse : écris {analyse}")
        r = json.loads(mesure.read_text(encoding="utf-8"))
        try:
            an = json.loads(analyse.read_text(encoding="utf-8"))
        except ValueError as x:
            raise Souci(f"L'analyse n'est pas un JSON valide : {x}")
        fautes, rappels = controler(r, an)
        for x in rappels:
            print("  À vérifier,", x)
        if fautes:
            raise Souci("À corriger dans l'analyse :\n  - " + "\n  - ".join(fautes))
        f = dossier / f"radar-{mesure.stem}.html"
        f.write_text(fabriquer(r, an, dossier), encoding="utf-8")
    except Souci as x:
        print(f"✗ {x}")
        sys.exit(1)
    print(f"Page prête : {f}")
    if not a.sans_ouvrir and not os.environ.get("RADAR_SANS_OUVRIR"):
        webbrowser.open(f.as_uri())


if __name__ == "__main__":
    main()
