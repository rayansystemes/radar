# Radar, un skill pour Claude

Tu ouvres Claude, tu écris « lance le radar », et il va comparer des centaines de vidéos de ta niche. Il te sort celles qui
viennent d'exploser, il t'explique pourquoi, et il écrit ta version, prête à tourner.

C'est la méthode que j'utilise pour choisir mes propres vidéos, refaite pour toi. — Rayan
([@rayan.systemes](https://www.instagram.com/rayan.systemes/))

## Ce qu'il fait que Claude ne fait pas tout seul
- **Il compare chaque vidéo à son propre compte.** 400 000 vues chez quelqu'un qui en fait 300 000, c'est normal. 400 000
  chez quelqu'un qui en fait 2 000, c'est une idée à prendre.
- **Il te montre la vraie première image et les vrais premiers mots** (sur YouTube, quand YouTube les donne), là
  où tout se joue.
- **Il cherche la contre-preuve.** La même idée a-t-elle marché ailleurs, ou c'était un coup de chance ? La page te le dit.
- **Il écrit ta version avec tes mots**, jamais une copie : il refuse un texte qui recopie l'original.
- **Il se souvient.** La fois d'après, il ne sort que le nouveau, et il s'appuie sur ce qui a marché chez toi.

Tu reçois une page à garder, avec les vidéos, les preuves et tes textes à copier.

## L'installer
Il faut un ordinateur et **Claude Code**, inclus dans les abonnements payants de Claude : l'onglet Code de l'app Claude sur
ordi, ou le terminal.

**Le plus simple** : colle le lien de cette page dans Claude Code et écris « installe ça ». Puis ouvre une nouvelle session et
écris « lance le radar ».

**À la main** : bouton vert « Code » → « Download ZIP », dézippe, renomme le dossier `radar` (sans `-main`) et mets-le dans
`~/.claude/skills/`.

### Pour Claude : l'installation
1. Clone ce dépôt dans `~/.claude/skills/radar` (s'il existe déjà, demande avant de le remplacer).
2. Vérifie que Python 3.9 ou plus répond (`python3 --version`, ou `py -3 --version` sur Windows). Sinon, propose de
   l'installer et attends son accord.
3. Dis à la personne que le skill a besoin de [yt-dlp](https://github.com/yt-dlp/yt-dlp), un outil libre qui lit les pages
   publiques (environ 40 Mo). Avec son accord, lance `python3 ~/.claude/skills/radar/scripts/radar.py installer` : il le prend
   sur la page officielle, vérifie son empreinte et le range dans le dossier du skill.
4. Dis-lui d'ouvrir une nouvelle session dans le dossier où elle travaille, et d'écrire « lance le radar ».

## T'en servir
| Tu dis | Il fait |
|---|---|
| « Lance le radar » | la première fois, 3 questions ; ensuite, plus aucune |
| « Je sais pas quoi poster » | pareil |
| « Pourquoi cette vidéo a percé ? » + le lien | il vérifie qu'elle a vraiment explosé, et il écrit ta version |
| « Ma vidéo a fait 12 000 vues » | il le note, et il en tient compte pour la suite |
| « C'est pas mon style » | il réécrit, et il retient |

**Le conseil qui change tout** : tourne la première le jour même, tant que l'idée est fraîche.

## Ce qu'il faut savoir
- **Il lit YouTube Shorts et TikTok.** Instagram cache ses vues à ceux qui n'ont pas de compte, et le radar ne se connecte
  jamais au tien. Mais ce qui marche sur Shorts et TikTok se refait très bien en Reel.
- **Il n'entend pas toujours ce qui est dit.** Sur TikTok jamais, sur YouTube pas à chaque fois : il travaille alors avec les
  images, le titre et les chiffres, et la page te le dit. Écoute la vidéo avant de tourner la tienne.
- **Il ne télécharge aucune vidéo.** Il lit des pages publiques, au rythme d'une personne. Une fois par semaine suffit.
- **Il ne garantit pas de vues.** Personne ne peut. Il t'évite de partir de zéro.
- Si YouTube change ses pages, il peut s'arrêter : écris-moi, je le répare.

## Pour aller plus loin
Il marche encore mieux avec mes deux autres skills : [second cerveau](https://github.com/rayansystemes/second-cerveau) et
[copywriter](https://github.com/rayansystemes/copywriter).

## Licence
MIT : tu peux l'utiliser, le modifier et le partager. La police Anton est sous licence SIL OFL (`assets/Anton-OFL.txt`).
yt-dlp est un projet indépendant, qui n'est pas dans ce dépôt.
