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

Le reste (ouverture, salon staff, ancienneté minimale, DM, texte d'introduction, formulaire, textes
des messages) se règle depuis le panel et est stocké par serveur dans `RecruitmentSettings`. Le bot
n'écrit aucun texte en dur : tout ce qu'il envoie vient de ces réglages.

## Formulaire

Un document JSON validé par `schemas.RecruitmentForm` et enregistré d'un bloc :

- `positions` : postes (`id`, `name`, `description`, `is_open`, `allow_primary`, `allow_secondary`,
  `lead_ids`, `openings`). `lead_ids` : responsables du poste, mentionnés par `{responsables}` dans le
  message staff. `openings` : nombre de places recherchées (1 à 99, ou `null` pour ne pas l'afficher),
  repris dans la section Recrutement du salon d'informations.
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

## Textes des messages (`RecruitmentSettings.templates`)

Modèle `RecruitmentTemplates` (`src/database/models/recruitment_templates.py`), remplacé d'un bloc
par `PUT /templates`. Chaque texte contient des variables `{nom}`. Une ligne dont toutes les
variables sont vides disparaît (pas de « Score : » orphelin). Une variable inconnue est refusée à
l'enregistrement.

- `staff_message` : message du salon staff, posté à l'arrivée puis modifié à chaque changement
  (statut, assignation, départ, valeurs du panel). Variables : `candidat`, `pseudo`, `member_id`,
  `poste_principal`, `postes_complementaires`, `postes`, `score`, `statut`, `date_entretien`,
  `assigne`, `envoyee_le`, `responsables`, `mentions`, `ancien_staff`, `lien`, et
  `site_<clé>` (valeurs que le panel enregistre sur la candidature, voir `site-values`).
- `staff_mention_ids` / `staff_mention_role_ids` : membres et rôles mentionnés à chaque candidature
  (`{mentions}`, sans doublon avec les responsables). Seuls ces rôles peuvent notifier, jamais
  @everyone. Une modification de message ne notifie pas une seconde fois.
- `status_labels`, `status_colours` (`#rrggbb`), `left_staff_label`, `none_label`,
  `common_score_label` : libellés et couleurs. Un statut absent garde sa valeur par défaut.
- `dms` : un DM par étape (`received`, puis un par statut). Texte vide = pas de DM pour cette étape
  (par défaut : réception, entretien, essai, acceptation, refus). Variables : `pseudo`, `postes`,
  `statut`, `date_entretien`, `message` (mot du staff joint au changement de statut), `lien`.

- `info` : section Recrutement du message d'informations (extension `informations`). `text` (variables
  `{postes}` et `{mis_a_jour}`), `closed_text` quand le recrutement est fermé ou qu'aucun poste n'est
  ouvert (vide = section masquée), `position_line` et `position_line_no_count` (variables `{poste}`,
  `{places}`, `{nombre}`), `one_opening` et `many_openings` (texte de `{places}`, variable `{nombre}`).

Chaque enregistrement des réglages, du formulaire ou des textes reconstruit le message d'informations
s'il est rattaché. Le champ `info_message` de la réponse dit comment ça s'est passé (`updated`,
`not_linked`, `message_missing`, `too_long`...). L'aperçu renvoie aussi la section dans `info`.

`POST /templates/preview` rend des textes non enregistrés sur une candidature existante, sans rien
envoyer, pour l'aperçu du panel.

## Routes génériques pour le panel

Pour que le panel puisse évoluer sans modifier le bot :

- `PUT /applications/{id}/site-values` : valeurs libres du panel sur une candidature (ex. avis des
  responsables), affichées par `{site_<clé>}`.
- `POST /applications/{id}/events` : événement du panel dans l'historique (`kind: site`, `data.type`).
- `POST /applications/{id}/dm` : DM libre au candidat, tracé (`dm_sent` ou `dm_failed`).
- `POST /staff-messages` : message libre dans le salon staff (rappels, bilans).
- `POST /applications/{id}/staff-message/refresh` : réaffiche le message staff avec les réglages
  actuels (le poste s'il n'a jamais été envoyé).

## Routes (`/recruitment/v1/guilds/{guild_id}`, clé API du panel)

| Méthode | Chemin | Rôle |
|---|---|---|
| GET / PUT | `/settings` | Réglages et formulaire courant / réglages seuls |
| PUT | `/form` | Remplace le formulaire |
| PUT | `/templates` | Remplace les textes, mentions, libellés et couleurs |
| POST | `/templates/preview` | Aperçu de textes sur une candidature, sans envoi |
| POST / GET | `/images`, `/images/{id}` | Image de question (multipart `image`) |
| GET | `/eligibility?member_id=` | Le membre peut-il postuler, sinon pourquoi |
| POST | `/applications` | Dépôt par le candidat |
| POST | `/applications/{id}/withdraw` | Retrait par le candidat (`member_id` vérifié) |
| GET | `/applications?status=&member_id=&assigned_to_id=` | Liste (statut répétable) |
| GET | `/applications/{id}` | Détail avec historique et notes |
| POST | `/applications/{id}/status` | Changement de statut (`reason` interne, `candidate_message` dans le DM) |
| POST | `/applications/{id}/assign` | Assignation à un recruteur |
| POST | `/applications/{id}/notes` | Note interne |
| POST | `/applications/{id}/left-staff` | Départ du staff d'un candidat accepté |
| PUT | `/applications/{id}/site-values` | Valeurs du panel (`{site_<clé>}`) |
| POST | `/applications/{id}/events` | Événement du panel dans l'historique |
| POST | `/applications/{id}/dm` | DM libre au candidat |
| POST | `/applications/{id}/staff-message/refresh` | Réaffiche le message staff |
| POST | `/staff-messages` | Message libre dans le salon staff |
| POST | `/applications/import` | Reprise d'une ancienne candidature (sans DM ni message) |

Les routes côté candidat font confiance au `member_id` envoyé : c'est au panel de l'avoir vérifié
via la connexion Discord.
