<!-- SPDX-License-Identifier: MIT -->
<!-- Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz -->

# informations

Le message du salon d'informations : présentation du serveur, réseaux, Tipeee, rôles de niveau et
d'activité vocale, recrutement et présentation du bot. Le bot le garde à jour et ses textes se
modifient depuis le panel.

## Fonctionnement

- `/informations_send` (administrateurs) envoie le message dans le salon courant, ou modifie celui de
  `message_url`, avec les sections choisies. Le message est alors mémorisé (`InformationsMessage`, un
  par serveur) avec ses sections.
- Les textes viennent de `InformationsMessage.texts` (modifiés depuis le panel), sinon de
  `translations.yml`. Dans `self_text`, `{bot}` est remplacé par la mention du bot.
- La section Recrutement est générée par l'extension `recruitment` à partir des postes ouverts et de
  leur nombre de places (`RecruitmentTemplates.info`). Chaque enregistrement côté recrutement
  reconstruit le message mémorisé.
- Discord limite le texte d'un message à 4000 caractères : un message plus long est refusé.

## Routes (`/informations/v1/guilds/{guild_id}`, clé API du panel)

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/message` | Message rattaché, sections, textes modifiés (`null` = défaut) et textes par défaut |
| PUT | `/message` | `channel_id`, `message_id` (un message du bot, ou `null` pour en envoyer un nouveau), `sections` : envoie ou reprend le message et le mémorise |
| PUT | `/texts` | Remplace les textes modifiés puis met le message à jour. 422 si trop long |
| POST | `/message/refresh` | Reconstruit le message. 409 si aucun n'est rattaché |
| DELETE | `/message` | Ne plus tenir le message à jour (le message et les textes restent) |

Le champ `result` des réponses vaut `updated`, `not_linked`, `channel_missing`, `message_missing`,
`forbidden`, `too_long` ou `failed`.
