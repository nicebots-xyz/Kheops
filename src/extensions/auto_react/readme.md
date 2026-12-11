<!-- SPDX-License-Identifier: MIT -->
<!-- Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz -->

# auto_react

Ajoute automatiquement une réaction aux messages postés dans un salon, éventuellement seulement
à ceux qui remplissent certains critères (image jointe, vidéo, fichier, lien).

## Commandes

Groupe `/auto-react` (`/reaction-auto` en français), réservé aux administrateurs :

| Commande  | Effet                                                                   |
|-----------|-------------------------------------------------------------------------|
| `add`     | Ouvre la modale de création, le salon courant présélectionné           |
| `edit`    | Ouvre la même modale, préremplie avec la règle choisie (autocomplétion) |
| `remove`  | Supprime la règle choisie                                               |
| `list`    | Liste les règles du serveur, groupées par salon                         |

## Une règle

- **Salon** : texte, annonces, forum, média ou vocal. Un forum inclut toujours ses publications.
- **Emoji** : emoji unicode collé tel quel, `<:nom:id>`, `nom:id`, ou simplement le nom d'un emoji
  du serveur (`:nom:` ou `nom`). Un emoji personnalisé d'un autre serveur où est le bot marche aussi.
- **Critères** : image, vidéo, n'importe quel fichier, lien. Aucun critère coché, la règle réagit à
  tous les messages. Image et vidéo se basent sur le type MIME des pièces jointes, à défaut sur
  l'extension du fichier. Les aperçus de liens (embeds) ne comptent pas comme images.
- **Mode** : avec plusieurs critères, le message doit tous les remplir (`all`) ou au moins un (`any`).
- **Options** : activée, ignorer les bots et webhooks (par défaut), inclure les fils du salon.

Un salon accepte au plus 20 règles (la limite de réactions distinctes d'un message Discord), et
un même emoji une seule fois.

## Fonctionnement

- Les règles activées sont gardées en mémoire et rechargées à chaque modification : l'écoute de
  `on_message` ne touche jamais la base.
- Seuls les messages normaux et les réponses sont concernés, pas les messages système.
- Si Discord répond qu'un emoji n'existe plus (emoji supprimé), la règle est désactivée. Les
  permissions manquantes sont seulement journalisées ; la modale prévient à l'enregistrement si
  le bot ne peut pas réagir dans le salon.

## Prérequis

L'extension active l'intent privilégié **Message Content** : sans lui, Discord n'envoie ni le texte
ni les pièces jointes des messages. Il doit aussi être activé sur le portail développeur
(*Bot > Privileged Gateway Intents*), sinon le bot ne peut pas se connecter.

```yaml
extensions:
  auto_react:
    enabled: true
```
