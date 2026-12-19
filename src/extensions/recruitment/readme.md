<!-- SPDX-License-Identifier: MIT -->
<!-- Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz -->

# recruitment

Recrutement du staff : formulaire de candidature configurable, suivi des candidatures, message dans
un salon staff et messages privés au candidat. Pas de commande Discord : le formulaire public et les
pages de suivi vivent sur le panel admin, qui passe par les routes HTTP ci-dessous. Nécessite la base
de données (`db.enabled`) et le stockage S3 (images des questions).

## Configuration

```yaml
extensions:
  recruitment:
    enabled: true
    dashboard_url: "https://kheops.stackrio.fr"  # liens du salon staff et des DM
```

Le reste (ouverture, salon staff, ancienneté minimale, DM, texte d'introduction, formulaire) se règle
depuis le panel et est stocké par serveur dans `RecruitmentSettings`.

## Formulaire

Un document JSON validé par `schemas.RecruitmentForm` et enregistré d'un bloc :

- `positions` : postes (`id`, `name`, `description`, `is_open`, `allow_primary`, `allow_secondary`).
  Le candidat choisit un poste principal facultatif et des postes complémentaires, au moins un en tout.
- `sections` : affichées dans l'ordre de la liste. `position_id: null` pour une section commune,
  sinon la section n'apparaît qu'aux candidats ayant choisi ce poste.
- Questions : `short_text`, `long_text` (avec `min_length`/`max_length`), `single_choice`,
  `multi_choice`, `rating` (1 à `rating_max`), images facultatives (`image_ids`).
- Chaque option de choix a un `score` : 1 réponse attendue, -1 réponse à éviter, 0 neutre. Le score
  par poste est calculé à l'envoi (choix unique : 1 point pour une option attendue. Choix multiple :
  +1 par option attendue cochée, -1 par option à éviter, jamais sous 0, sur le nombre d'options
  attendues). Il n'est destiné qu'au staff.

Chaque candidature garde une copie des sections qu'elle a remplies (`form_snapshot`) : modifier le
formulaire ne change jamais une candidature existante. Les images ne sont jamais supprimées pour la
même raison.

## Cycle de vie

`new` → `reviewing` / `on_hold` → `interview` (date obligatoire) → `trial` → `accepted` ou
`rejected`. `withdrawn` est réservé au candidat. Un seul dossier actif (`new` à `trial`) par membre.
Un candidat accepté qui quitte ensuite le staff garde son dossier `accepted`, marqué `left_staff`.
Toute action est tracée dans `RecruitmentApplicationEvent` (statut, assignation, départ, DM non
délivré), les notes internes dans `RecruitmentApplicationNote`.

DM envoyés (si activés) : réception, entretien, période d'essai, acceptation, refus.

## Routes (`/recruitment/v1/guilds/{guild_id}`, clé API du panel)

| Méthode | Chemin | Rôle |
|---|---|---|
| GET / PUT | `/settings` | Réglages et formulaire courant / réglages seuls |
| PUT | `/form` | Remplace le formulaire |
| POST / GET | `/images`, `/images/{id}` | Image de question (multipart `image`) |
| GET | `/eligibility?member_id=` | Le membre peut-il postuler, sinon pourquoi |
| POST | `/applications` | Dépôt par le candidat |
| POST | `/applications/{id}/withdraw` | Retrait par le candidat (`member_id` vérifié) |
| GET | `/applications?status=&member_id=&assigned_to_id=` | Liste (statut répétable) |
| GET | `/applications/{id}` | Détail avec historique et notes |
| POST | `/applications/{id}/status` | Changement de statut par le staff |
| POST | `/applications/{id}/assign` | Assignation à un recruteur |
| POST | `/applications/{id}/notes` | Note interne |
| POST | `/applications/{id}/left-staff` | Départ du staff d'un candidat accepté |
| POST | `/applications/import` | Reprise d'une ancienne candidature (sans DM ni message) |

Les routes côté candidat font confiance au `member_id` envoyé : c'est au panel de l'avoir vérifié
via la connexion Discord.
