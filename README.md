![Nuclear Protection](docs/images/banner.png)

# Nuclear Protection — jouer en réseau

Un joueur **héberge** (serveur + joueur), les autres **rejoignent** avec un **code** (en ligne)
ou une adresse IP (réseau local, port **7777 en UDP** par défaut).
2 ou 4 joueurs (équipes équilibrées : 1/1 ou 2/2).

## 1. En ligne avec un code (le plus simple)
1. L'hôte laisse **En ligne (code)**, choisit la durée et clique **Créer la partie**.
2. Le lobby affiche un code de 6 caractères : **Copier le code** et l'envoyer aux amis.
3. Les autres tapent ce code et cliquent **Se connecter**. Ni VPN, ni box à régler ; il faut Internet.

Tout le monde doit avoir la **même version** du jeu. Le code ne marche plus quand l'hôte quitte.
Le trafic passe par Unity Relay (service du projet Unity Cloud lié).

## 2. Même réseau local, avec l'IP (marche sans Internet)
1. L'hôte choisit **Local (IP)**, puis la durée, et clique **Créer la partie**. Le lobby affiche ses IP locales (ex. `192.168.1.62`).
2. Les autres saisissent cette IP à la place du code (et le port), puis **Se connecter**.
3. À la première ouverture, Windows demande d'autoriser le jeu dans le pare-feu : accepter (réseau privé).

## 3. À distance sans code : VPN type Tailscale ou ZeroTier
En mode **Local (IP)** :
1. Tout le monde installe [Tailscale](https://tailscale.com) (ou ZeroTier) et rejoint le même réseau.
2. L'hôte donne son IP Tailscale (`100.x.y.z`), affichée aussi dans la liste du lobby.
3. Les autres rejoignent avec cette IP. Aucune redirection de port nécessaire.

## 4. À distance sans code : redirection de port
En mode **Local (IP)** :
1. Sur la box de l'hôte, rediriger **UDP 7777** vers l'IP locale du PC hôte.
2. Les autres rejoignent avec l'**IP publique** de l'hôte (voir un site type « what is my ip »).
3. ⚠️ Si le fournisseur d'accès utilise du **CGNAT** (fréquent en 4G/5G et chez certains FAI fibre),
   l'IP publique est partagée et la redirection **ne marchera pas**. Dans ce cas, utiliser le code (option 1).

## Tester seul sur un PC
- **Multiplayer Play Mode** (installé) : `Window > Multiplayer > Multiplayer Play Mode`, activer un « Player 2 ».
  Un joueur héberge, l'autre rejoint `127.0.0.1`.
- Ou lancer un build plusieurs fois. Arguments de test utiles :
  `-np-host 7` (héberge 7 min), `-np-online 1` (héberge en ligne, le code est écrit dans le log), `-np-join 127.0.0.1` (ou un code), `-np-name Bob`, `-np-team Tir`, `-np-port 7777`, `-np-start 2` (l'hôte lance dès que 2 joueurs sont prêts).
- Le bouton Play de l'éditeur démarre toujours depuis la scène `Boot`
  (désactivable : menu `Nuclear Protection > Play depuis Boot`).

## Réglages
Tout est dans `Assets/_Game/Config/GameConfig.asset` (port, durées, nombre de joueurs, etc.).

## Difficulté et guide
- **Difficulté** : l'hôte la choisit dans le lobby (Recrue, Normal, Difficile, Expert, ou Perso avec des curseurs).
  Les préréglages et les limites des curseurs sont dans `GameConfig.asset > difficulty`.
- **Guide du jeu** : bouton « GUIDE DU JEU » en bas à gauche du menu principal. Le texte est dans `GameConfig.asset > guide`.
- À 2 joueurs (un seul téléphone), il n'y a jamais de faux ordre (`calls > falseOrdersWithSharedPhone` pour le réactiver).
