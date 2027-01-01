# Prompt du logo et de la charte graphique Hygie

Rédigé le 1er janvier 2027, pendant le jalon J2 (Réf. 70 du backlog), à partir des 33 choix faits en séance. Il complète [prompt-passage-mobile.md](prompt-passage-mobile.md), qui décrit les écrans.

**Mode d'emploi.** Le même brief est lancé dans deux outils, puis on garde le meilleur résultat :
- **Canva** : logo et supports imprimés (prompts A et C) ;
- **Google Stitch** : charte appliquée aux écrans (prompt B).

Les prompts sont en anglais, car les générateurs le comprennent mieux. La version française, pour relire, est à la section 7. Les textes qui s'affichent dans les maquettes restent en français.

---

## 1. Décisions prises

| Sujet | Choix |
|---|---|
| Nom dans le logo | « Hygie » seul |
| Type de logo | Emblème en **carré arrondi** (badge). En petit format, le **symbole seul, sans texte**. |
| Symbole | **Goutte d'eau** qui contient un **H** (formé par l'espace vide ou par le reflet), avec une **étincelle** dorée |
| Logo plat ou 3D | Logo **plat vectoriel** de référence, décliné en **version verre / 3D** pour l'icône, l'écran de démarrage et les réseaux |
| Personnalité | D'abord **fiable et ponctuelle**, puis premium, proche et chaleureuse, moderne et tech |
| Couleurs | **Bleu roi** (marque), **turquoise** eau (actions), **or satiné** en touche rare (étincelle, liseré, abonnement, 5 étoiles) |
| Identité ivoirienne | Très subtile, voire aucune |
| Typographie | **Serif moderne** pour le mot « Hygie » et les grands titres, **sans-serif très lisible** pour le reste |
| Icônes d'applications | Même symbole, fonds inversés : **Client** sur fond bleu roi, **Agent** sur fond blanc |
| Signature | Cinq pistes à proposer, en français et en anglais |
| Ton | **Vouvoiement chaleureux**, phrases courtes |
| Icônes d'interface | **Pleines** (solid) |
| Visuels | **Illustrations maison** : **3D**, formes stylisées, **verre dépoli** |
| Verre dépoli | **Partout** dans l'interface, avec une **version de repli automatique** sur les téléphones lents ou en économie d'énergie : même teinte, sans flou |
| Arrondis | Généreux : cartes de 20 à 24 dp, boutons en pilule |
| Animations | **Riches et spectaculaires**. Le réglage « réduire les animations » du téléphone est respecté. |
| Thèmes | **Clair et sombre à égalité**, chaque écran clé livré dans les deux |
| Références | Apple (verre d'iOS 26), Revolut (fintech premium, sombre, 3D), Airbnb (chaleur, réservation fluide) |
| À éviter | Clichés du lavage auto, look « généré par IA », look médical ou pharmacie, or clinquant |
| Livrables | Logo complet, palette et tokens, typographie, icônes, illustrations, supports hors application |

## 2. Palette de départ (contrastes vérifiés)

Ces valeurs sont un point de départ. L'outil peut les ajuster, à condition de garder les contrastes. Chaque ratio a été calculé avec la formule WCAG 2.x :
- texte normal : 4,5:1 au moins ;
- grands textes et formes : 3:1 au moins.

| Rôle | Valeur | Contraste vérifié |
|---|---|---|
| Bleu roi, marque | `#1F3FBF` | texte blanc dessus : 8,33:1 ; lui-même sur fond clair : 7,77:1 |
| Bleu roi éclairci (thème sombre, texte et liens) | `#5B8CFF` | sur bleu nuit : 5,81:1 |
| Bleu nuit, fond sombre et texte du thème clair | `#0A1230` | sur fond clair : 17,15:1 |
| Fond clair | `#F5F7FC` | — |
| Texte clair du thème sombre | `#E8ECF7` | sur bleu nuit : 15,56:1 |
| Turquoise eau, actions | `#22C3D6` | **texte bleu nuit dessus** : 8,62:1. Texte blanc dessus : 2,13:1, **interdit**. |
| Turquoise appuyé / foncé | `#0B7C8F` | texte blanc dessus : 4,89:1 |
| Or satiné (thème sombre, formes) | `#C9A54C` | sur bleu nuit : 7,85:1 ; sur bleu roi : 3,56:1, donc **formes et grands éléments seulement** |
| Or foncé (texte en thème clair) | `#8C6D1F` | sur fond clair : 4,53:1 |

---

## 3. Prompt A : logo (Canva, ou tout générateur d'images)

```text
Design a brand emblem for "Hygie", a premium at-home car washing service in Abidjan
that comes to the client's door at dawn (4:00–6:30) and at night (20:00–00:00).
The brand must feel, in this order: reliable and punctual, then premium, warm and modern.

EMBLEM
- Shape: a rounded square badge (squircle, like a modern app icon), royal blue #1F3FBF,
  with a very thin satin-gold inner border #C9A54C.
- Central symbol: a single water drop whose negative space (or inner highlight) forms a
  clean capital "H". A small four-point sparkle in satin gold sits at the drop's upper
  right, like light catching a freshly polished car.
- Wordmark: "Hygie" in a modern high-contrast serif (in the spirit of Fraunces,
  Instrument Serif or DM Serif Display), white, placed below the drop inside the badge.
- The symbol must also work ALONE, without the word, at 24 px (notification icon,
  favicon): simple, bold, few details.

VERSIONS TO PRODUCE
1. Flat vector master: full badge, color.
2. Flat monochrome: all white; all royal blue.
3. Symbol only (drop + H + sparkle), color and monochrome.
4. Glass version for app icon, splash and social media: the drop in frosted glass with soft
   depth and a gentle gold glint; same silhouette as the flat master.
5. Two app icons, same symbol with inverted backgrounds:
   - "Hygie Client": white drop with gold sparkle on royal blue;
   - "Hygie Agent": royal blue drop with gold sparkle on white.

STYLE
- Premium, calm, precise, trustworthy. Think Apple's glass materials, Revolut's
  premium dark fintech, Airbnb's warmth.
- Gold is a rare, satin, refined accent: never shiny, metallic or "bling".

AVOID
- Car-wash clichés: soap bubbles, sponges, water jets, splashing cars, mascots.
- Medical or pharmacy look: green cross, caduceus, hospital feel.
- Generic AI look: purple gradients, neon glows, random 3D blobs, stock illustration feel.
- Any flag, map or literal national symbol.

Output on plain background, centered, high resolution, several distinct proposals.
```

## 4. Prompt B : charte graphique appliquée aux écrans (Google Stitch)

```text
Create the visual identity and design system for two Flutter Android apps of "Hygie",
a premium at-home car washing service in Abidjan (slots: dawn 4:00–6:30 and night
20:00–00:00). Apps: "Hygie Client" (customers book, pay outside the app, follow the
wash with before/after photos, rate it) and "Hygie Agent" (washers see today's missions,
take before/after photos, team leader plans missions).
Brand priority: reliable and punctual first, then premium, warm and modern.
All on-screen text in FRENCH, formal "vous", warm and short.

BRAND
- Logo: rounded-square royal blue badge, water drop with an "H" in its negative space,
  small satin-gold sparkle, wordmark "Hygie" in a modern serif.
- Colors (keep these contrast rules):
  - Royal blue #1F3FBF = brand. In dark theme, text/links use #5B8CFF.
  - Night navy #0A1230 = dark background and light-theme text. Light background #F5F7FC.
  - Water turquoise #22C3D6 = primary action buttons, ALWAYS with navy #0A1230 text
    (never white text on it). Pressed state #0B7C8F with white text.
  - Satin gold #C9A54C = rare accent only: logo sparkle, thin borders, subscription
    badge, 5-star ratings. In light theme, gold text uses #8C6D1F.
  - Define success, warning, error and info colors for both themes, each with text
    contrast >= 4.5:1. Status is never shown by color alone (icon + label too).
- Typography: modern high-contrast serif for "Hygie" and large titles only; a highly
  legible sans-serif (Inter or Manrope) for everything else. Provide a type scale.
- Icons: solid (filled) style, consistent stroke-free shapes.
- Shapes: generous radii, cards 20–24 dp, pill-shaped buttons, 48 dp touch targets.

MATERIAL: FROSTED GLASS EVERYWHERE
- Cards, bottom navigation bar, sheets, dialogs and top bars are frosted glass over soft
  royal blue / turquoise / navy depth in the background.
- Dark theme: translucent white surface, strong blur, 1 px light border.
  Light theme: milky translucent white surface, blur, subtle shadow.
- Show the FALLBACK too: on slow phones or battery saver, glass becomes a semi-opaque
  surface of the same tint, without blur. Text contrast stays >= 4.5:1 in every case.

ILLUSTRATIONS
- In-house 3D illustrations with stylized shapes and glass: a glass water drop, a
  stylized car silhouette catching a gold glint, a dawn/night sky. Used for onboarding,
  empty states and success screens. No people, no stock look.

MOTION (describe in annotations)
- Rich and spectacular: parallax on glass cards, 3D illustrations that float and react to
  scroll, shared-element transitions between a booking card and its detail, a signature
  animation when a wash is done (the drop fills with light and the gold sparkle glints).
- Everything has a calm alternative when the phone's "reduce motion" setting is on.

SCREENS TO DESIGN, EACH IN LIGHT AND DARK THEME
1. Style guide board: logo versions, palette with roles, type scale, icons, buttons
   (primary, secondary, text, disabled, loading), inputs, chips, status badges
   (en attente, confirmée, terminée, annulée), cards, empty and error states.
2. Hygie Client, "Accueil": next wash card (date, créneau Matin/Soir, statut, lieu),
   big "Réserver" button, current subscription month (lavages restants, reste à payer),
   notification bell with unread badge; bottom bar: Accueil, Réservations, Abonnement, Profil.
3. Hygie Client, "Réserver" step 3 of 5: map with a draggable pin, required landmark field
   ("repère", e.g. "portail bleu, à côté de la pharmacie"), water point toggle, stepper.
4. Hygie Client, "Suivi du lavage": status planifiée → en cours → terminée, start/end
   times, before/after photos side by side, "Signaler un problème".
5. Hygie Agent, "Missions du jour": missions grouped by Matin / Soir, each with client,
   one-tap call, place, vehicle, status; "hors connexion" and "en attente d'envoi" states;
   bottom bar: Aujourd'hui, Envois, Profil (+ Planifier for team leader).

AVOID
- Car-wash clichés (bubbles, sponges, splashing water), medical look (green cross),
  generic AI look (purple gradients, neon, identical cards), shiny "bling" gold,
  invented prices: show amounts as "5 000 FCFA" placeholders only.
```

## 5. Prompt C : supports hors application (Canva)

```text
Using the "Hygie" brand (royal blue #1F3FBF, water turquoise #22C3D6, rare satin gold
#C9A54C, night navy #0A1230; rounded-square emblem with a water drop forming an "H" and a
gold sparkle; modern serif wordmark; premium, reliable, punctual, warm), design:
1. Agent uniform: polo shirt front (small emblem on chest) and back (symbol + "Hygie"),
   royal blue and navy variants, with a reflective detail for night work.
2. Vehicle magnet / sticker for the team's car or scooter, readable from 10 meters.
3. Business card, front and back.
4. Social media post template, 1080x1350, with a before/after photo slot and a short French
   headline.
5. WhatsApp / profile picture: symbol only, centered, safe in a circle crop.
Same avoid list: no bubbles, no sponges, no medical look, no shiny gold, no purple gradients.
```

## 6. Pistes de signature à soumettre (FR / EN)

Proposer ces cinq pistes et en ajouter cinq autres :
1. « Propre avant votre réveil » / « Clean before you wake »
2. « À l'heure. Impeccable. » / « On time. Spotless. »
3. « Votre voiture brille pendant que vous dormez » / « Your car shines while you sleep »
4. « La propreté, ponctuelle » / « Punctual clean »
5. « On vient à vous, à l'aube comme la nuit » / « We come to you, at dawn or by night »

---

## 7. Version française, pour relire

**Prompt A : logo.** Emblème pour « Hygie », lavage de voitures à domicile haut de gamme à Abidjan, qui passe à l'aube (4h–6h30) et la nuit (20h–00h). La marque doit inspirer, dans cet ordre : fiabilité et ponctualité, puis le haut de gamme, la chaleur et la modernité.
- **Badge** : carré arrondi bleu roi, avec un liseré intérieur or satiné très fin.
- **Symbole** : une goutte d'eau dont l'espace vide (ou le reflet) dessine un H, et une petite étincelle dorée à quatre branches en haut à droite.
- **Nom** : « Hygie » en serif moderne contrasté, en blanc, sous la goutte.
- **Lisibilité** : le symbole seul doit rester lisible à 24 px.
- **Versions** :
  - badge plat vectoriel en couleur ;
  - monochromes blanc et bleu roi ;
  - symbole seul ;
  - version verre (goutte en verre dépoli, reflet doré) ;
  - icône Client (goutte blanche sur bleu roi) et icône Agent (goutte bleu roi sur blanc).
- **Or** : rare, satiné, jamais clinquant.
- **À éviter** : bulles, éponges, jets d'eau, mascotte, croix verte ou caducée, dégradés violets, néons, drapeau.

**Prompt B : charte sur écrans.**
- **Applications** : Hygie Client et Hygie Agent, textes en français avec vouvoiement.
- **Couleurs** : celles de la section 2, avec leurs règles de contraste.
- **Typographie** : serif pour le nom et les grands titres, Inter ou Manrope pour le reste.
- **Icônes et formes** : icônes pleines, arrondis généreux, cibles tactiles de 48 dp.
- **Matière** : verre dépoli partout, avec la version de repli sans flou.
- **Illustrations** : 3D en verre (goutte, voiture stylisée, ciel d'aube ou de nuit), sans personnages.
- **Animations** : riches (parallaxe, transitions partagées, animation signature de fin de lavage), avec une alternative sobre si le téléphone demande moins d'animations.
- **Écrans**, chacun en clair et en sombre :
  1. planche de style ;
  2. Accueil client ;
  3. Réserver, étape du lieu ;
  4. Suivi du lavage ;
  5. Missions du jour de l'agent.

**Prompt C : supports.** Polo des agents, avec un détail réfléchissant pour la nuit. Aimant de véhicule, lisible à 10 mètres. Carte de visite. Modèle de publication 1080×1350 avec une zone avant/après. Photo de profil WhatsApp.

## 8. Choisir entre Canva et Stitch

Noter chaque proposition de 1 à 5 sur ces critères :

| Critère | Question à se poser |
|---|---|
| Lisibilité en petit | Le symbole seul se reconnaît-il à 24 px, en blanc sur bleu roi ? |
| Le H | Se lit-il sans explication, sans alourdir la goutte ? |
| Ponctualité et confiance | Est-ce qu'on confierait ses clés à cette marque à 4h du matin ? |
| Or maîtrisé | Reste-t-il rare et satiné ? |
| Hors des clichés | Aucun élément de la liste « À éviter » ? |
| Déclinaisons | Fonctionne-t-il en plat, en verre, en monochrome et imprimé sur un polo ? |
| Deux thèmes | Les écrans sont-ils aussi soignés en clair qu'en sombre ? |

Le logo retenu doit exister en **SVG vectoriel**. Si l'outil ne livre qu'une image, il faudra le redessiner en vectoriel (Figma) avant J3.

## 9. Ensuite

1. Choisir le logo et la charte, puis me les envoyer : fichiers ou liens Canva et Stitch.
2. Je fige la charte en jetons Flutter (couleurs, typographie, arrondis, verre et repli) et j'applique la couleur finale au back-office.
3. Maquettes des écrans C1 à C17 et A1 à A12, avec la charte retenue.
4. J3 : le paquet commun, puis Hygie Client.
