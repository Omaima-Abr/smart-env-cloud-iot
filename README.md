# Smart Environment : plateforme IoT de surveillance et de régulation de salles

**Projet de fin de module : Cloud Computing et Internet des Objets (IoT)**
Faculté des Sciences d'Oujda, filière IA/DI, semestre 5, année universitaire 2026-2027
Sujet 1 : Smart Environment (surveillance et régulation environnementale)


Réalisé par  Omaima Abarkane
Encadrant Belouch Mustapha 
Date de remise  20 décembre 2026 

---

## 1. Présentation

Ce projet met en œuvre une plateforme IoT complète, de bout en bout, sans matériel physique. Quatre salles virtuelles (une salle de cours, un bureau, un laboratoire et un amphithéâtre) produisent des mesures de température, d'humidité et de CO2. Une passerelle valide ces mesures, une plateforme évalue l'état de chaque salle, déclenche des alertes et commande automatiquement la ventilation. L'ensemble des données est enregistré dans une base de données temporelle et présenté dans un tableau de bord permettant également la commande manuelle des équipements.

Fonctionnalités principales :

- simulation de quatre salles, chacune dotée d'un identifiant, d'une occupation et d'une exposition propres ;
- mesure de la température, de l'humidité et du CO2 ;
- un actionneur (ventilation) par salle, commandé par la plateforme ;
- état par salle (normal, attention, critique) et alertes en cas de dépassement des seuils ;
- régulation automatique de la ventilation avec hystérésis ;
- commande manuelle depuis l'interface, avec retour au mode automatique ;
- enregistrement des mesures, états, commandes, alertes et erreurs ;
- déploiement de l'ensemble par une seule commande `docker compose up`.

## 2. Architecture

![Schéma d'architecture](docs/schema.png)

L'architecture respecte le découpage en couches demandé par le sujet.

| Couche            | Rôle                                                        | Technologie                                                                       |
|-------------------|-------------------------------------------------------------|------------------------------------------------|
| Objets IoT        | Simuler les capteurs et les actionneurs                     | Python (bibliothèque paho-mqtt), conteneeur `objets` |
| Communication     | Transporter les mesures, les états et les commandes         | Protocole MQTT, broker Mosquitto                    |
| Passerelle (edge) | Valider, lisser (moyenne glissante de 3 mesures) et relayer | Node-RED, onglet « Passerelle»              |
| Plateforme        | Calculer les états, réguler, générer les alertes            | Node-RED, onglet « Plateforme»   |              
| Stockage          | Conserver mesures, états, commandes, alertes et erreurs     | InfluxDB 2, alimenté par l'onglet « Stockage »      |
| Application       | Afficher les données et envoyer des commandes               | Node-RED Dashboard 2.0, onglet « Application » |
| Déploiement       | Lancer et relier les services                               | Docker Compose                                |

## 3. Prérequis

- Docker Desktop (ou Docker Engine) avec Docker Compose version 2 ;
- un accès à Internet lors du premier lancement (téléchargement des images) ;
- les ports locaux 1880 et 8086 disponibles.

## 4. Installation et lancement

1. Créer le fichier de configuration à partir du modèle fourni :

   ```
   copy example.env .env        (Windows)
   cp example.env .env          (Linux, macOS)
   ```

2. Ouvrir le fichier `.env` et remplacer **toutes** les valeurs par des valeurs personnelles :

   | Variable                           | Rôle                                                       |
   |------------------------------------|------------------------------------------------------------|
   | `MQTT_USER`, `MQTT_PASSWORD`       | Compte du broker Mosquitto                                 |
   | `NODERED_USER`, `NODERED_PASSWORD` | Accès à l'éditeur Node-RED et au tableau de bord           |
   | `NODERED_CREDENTIAL_SECRET`        | Phrase secrète de chiffrement des identifiants de Node-RED |
   | `INFLUX_USER`, `INFLUX_PASSWORD`   | Compte administrateur d'InfluxDB (8 caractères minimum)    |
   | `INFLUX_TOKEN`                     | Jeton d'accès à InfluxDB                                   |


3. Lancer l'ensemble des services :

   docker compose up -d --build


## 5. Accès aux services

| Service                  | Adresse                               | Identifiants                         |
|--------------------------|---------------------------------------|--------------------------------------|
| Tableau de bord          | http://localhost:1880/dashboard/      | `NODERED_USER` et `NODERED_PASSWORD` |
| Éditeur Node-RED         | http://localhost:1880                 | `NODERED_USER` et `NODERED_PASSWORD` |
| Base de données InfluxDB | http://localhost:8086                 | `INFLUX_USER` et `INFLUX_PASSWORD`   |
| Broker MQTT              | non exposé en dehors du réseau Docker | `MQTT_USER` et `MQTT_PASSWORD`       |


## 6. Structure du projet

docker-compose.yml          définition des quatre services : mosquitto, objets, influxdb, nodered
example.env                 modèle du fichier .env 
mosquitto/mosquitto.conf    configuration du broker (authentification, persistance)
objets/                     simulateur Python des salles (Dockerfile, app.py)
node-red/                   Dockerfile, flows.json (quatre onglets), settings.js
node-red/build_flows.js     script générant flows.json, contenant le code des fonctions
docs/                       schéma d'architecture (`schema.png`) et rapport technique

Le fichier `flows.json` est généré à partir de `build_flows.js`. Après toute modification de ce dernier, il se régénère par :

docker run --rm -v "${PWD}\node-red:/w" -w /w node:22-alpine node build_flows.js

## 7. Salles simulées

| Identifiant | Nom            | Occupation simulée | Exposition | Actionneur  |
|-------------|----------------|--------------------|------------|-------------|
| `salle1`    | Salle de cours | 20 personnes       | Sud        | ventilation |
| `bureau1`   | Bureau         | 2 personnes        | Nord       | ventilation |
| `labo1`     | Laboratoire    | 10 personnes       | Est        | ventilation |
| `amphi1`    | Amphithéâtre   | 30 personnes       | Ouest      | ventilation |

L'occupation influence l'évolution du CO2, de la température et de l'humidité. L'exposition détermine la température de base de la salle. Ces caractéristiques sont définies dans `objets/app.py`.

## 8. Convention de nommage MQTT et format des messages

| Topic                                     | Émetteur                      | Contenu                                                     |
|-------------------------------------------|-------------------------------|-------------------------------------------------------------|
| `campus/<salle>/mesures`                  | objets                        | mesures brutes                                              |
| `campus/<salle>/ventilation/commande`     | passerelle                    | `{"id","timestamp","action":"ON"/"OFF"}`                   |
| `campus/<salle>/ventilation/etat`         | objets                        | état réel de la ventilation (message conservé)              |
| `campus/<salle>/simulation`               | opérateur                     | `{"occupation":150}` (pilotage de la démonstration)         |
| `plateforme/<salle>/mesures`              | passerelle                    | mesures validées et lissées                                 |
| `plateforme/<salle>/etat_salle`           | plateforme                    | état de la salle (message conservé)                         |
| `plateforme/<salle>/ventilation/commande` | plateforme ou tableau de bord | ordre de ventilation                                        |
| `plateforme/<salle>/ventilation/etat`     | passerelle                    | état de la ventilation (message conservé)                   |
| `plateforme/<salle>/mode`                 | tableau de bord               | `{"id","timestamp","mode":"auto"/"manuel"}` (conservé)     |
| `plateforme/alertes`                      | plateforme                    | alertes critiques et retours à la normale                   |
| `plateforme/erreurs`                      | passerelle                    | messages rejetés, avec le motif                             |

Tous les messages sont au format JSON et comportent au minimum un identifiant, un horodatage UTC et les valeurs. Exemple :

```json
{"id": "salle1", "timestamp": "2026-12-11T14:30:00Z", "temperature": 24.5, "humidite": 48, "co2": 1120}
```

## 9. Seuils et règles de fonctionnement

| Mesure           | Normal        | Attention                               | Critique                   |
|---               |---------------|-----------------------------------------|----------------------------|
| Température (°C) | de 18 à 26    | de 15 à moins de 18, ou plus de 26 à 30 | moins de 15, ou plus de 30 |
| Humidité (%)     | de 30 à 60    | de 20 à moins de 30, ou plus de 60 à 70 | moins de 20, ou plus de 70 |
| CO2 (ppm)        | moins de 1000 | de 1000 à 1500                          | plus de 1500               |

- L'état d'une salle correspond au niveau le plus grave de ses trois mesures.
- **Régulation automatique** : la ventilation est activée au-dessus de 1000 ppm de CO2 et désactivée en dessous de 800 ppm (hystérésis évitant les commutations répétées).
- **Alertes** : une alerte est publiée lorsqu'une salle devient critique, puis lorsqu'elle cesse de l'être.
- **Mode manuel** : depuis le tableau de bord, une salle peut passer en mode manuel. La régulation automatique est alors suspendue pour cette salle et les boutons de commande sont activés. Le retour au mode automatique rétablit la régulation.

## 10. Scénario de démonstration

Après avoir ouvert le tableau de bord, ouvrir un terminal dans le conteneur du broker :

docker compose exec mosquitto sh
mosquitto_pub -u "$MQTT_USER" -P "$MQTT_PASSWORD" -t campus/salle1/simulation -m '{"occupation":150}'

1. Le CO2 de `salle1` augmente ; la salle passe à l'état attention puis critique et une alerte est affichée.
2. La ventilation est activée automatiquement.
3. En remettant l'occupation à 20 (`{"occupation":20}`), la salle revient à l'état normal, une alerte de retour à la normale est publiée et la ventilation est désactivée sous 800 ppm.
4. L'ensemble de ces événements est consultable dans InfluxDB.

Pour observer les messages de la plateforme en temps réel :

docker compose exec mosquitto sh -c 'mosquitto_sub -u "$MQTT_USER" -P "$MQTT_PASSWORD" -t "plateforme/#" -v'


## 11. Tests

| N° | Test                   | Action                                                                            | Résultat attendu                                  |
|----|------------------------|-----------------------------------------------------------------------------------|---------------------------------------------------|
| T1 | Démarrage              | `docker compose up -d --build`                                                    |quatre services démarrés, tableau de bord accessible |
| T2 | Réception des mesures  | écouter `plateforme/#`                                                            | une mesure lissée par salle toutes les 5 secondes |
| T3 | Message invalide       | publier `{"temperature":24,"humidite":400,"co2":900}` sur `campus/salle1/mesures` | message sur `plateforme/erreurs`, système toujours actif |
| T4 | Commande invalide      | publier `{"action":"TURBO"}` sur `plateforme/salle1/ventilation/commande`         | erreur « action invalide », aucune commande relayée |
| T5 | Régulation automatique | laisser le CO2 dépasser 1000 ppm | commande `ON` automatique, puis `OFF` sous 800 ppm |
| T6 | Alerte                 | simuler une occupation de 150 dans `salle1` | alerte critique, puis alerte de retour à la normale |
| T7 | Commande manuelle      | tableau de bord : mode Manuel, puis Ventilation OFF | l'état affiché change après confirmation de l'actionneur |
| T8 | Persistance            | `docker compose down`, puis `docker compose up -d` | mode manuel conservé, historique InfluxDB conservé |
| T9 | Service indisponible   | `docker compose stop influxdb` | avertissements dans les journaux de Node-RED, le reste du système continue ; reprise après `docker compose start influxdb` |
| T10 | Accès anonyme         | ouvrir le tableau de bord sans identifiant ; lancer `mosquitto_sub` sans `-u` | accès refusé (erreur 401, échec d'authentification) |
| T11 | Quatrième salle       | observer la carte « Amphithéâtre » et simuler `{"occupation":150}` sur `campus/amphi1/simulation` | mesures, alertes et régulation identiques aux autres salles |

## 12. Consultation de la base de données

Dans InfluxDB (http://localhost:8086), ouvrir **Data Explorer**, choisir **Script Editor**, saisir la requête puis cliquer sur **Submit** :

from(bucket: "smart_env")
  |> range(start: -30m)
  |> filter(fn: (r) => r._measurement == "mesures" and r._field == "co2")


Tables disponibles : `mesures`, `etat_salle`, `ventilation`, `commandes`, `alertes` et `erreurs`. Les données sont conservées pendant 30 jours. Pour une salle précise, ajouter la condition `and r.salle == "amphi1"` dans le filtre.

## 13. Sécurité

- **Aucun accès anonyme** : le broker Mosquitto, Node-RED (éditeur et tableau de bord) et InfluxDB exigent une authentification.
- **Secrets hors du code** : toutes les valeurs sensibles se trouvent dans le fichier `.env`. Aucune valeur par défaut n'est présente dans le code.
- **Exposition réseau minimale** : le broker MQTT n'est pas exposé en dehors du réseau Docker ; Node-RED et InfluxDB ne sont joignables que depuis la machine locale.
- **Identifiants protégés** : les identifiants MQTT de Node-RED sont injectés au démarrage et conservés sous forme chiffrée ; ils ne figurent pas dans `flows.json`.
- **Validation des entrées** : format JSON, champs obligatoires, plages de valeurs physiquement possibles et valeurs de commande sont contrôlés ; tout message invalide est rejeté et journalisé sans interrompre le système.

## 14. Persistance des données

Les volumes Docker `mosquitto-data`, `influx-data` et `nodered-data` conservent les messages retenus, les mesures et la configuration après un redémarrage des conteneurs. La commande `docker compose down -v` supprime ces volumes ; elle ne doit être utilisée que pour repartir d'un état vierge.

## 15. Arrêt du projet

docker compose down        arrête les services et conserve les données
docker compose down -v     arrête les services et supprime les données

## 16. Dépannage

| Problème                               | Cause probable                                      | Solution                                          |
|----------------------------------------|-----------------------------------------------------|---------------------------------------------------|
| Message `.env not found`               | le fichier `.env` n'a pas été créé                  | copier `example.env` en `.env`                    |    
| Message `Variable manquante dans .env` | une variable est absente ou vide                    |la compléter, puis exécuter `docker compose up -d` |
| Page « Cannot GET /dashboard/ »        | image Node-RED obsolète                             | exécuter `docker compose up -d --build`           |
| Message `Login failed`                 | identifiants différents de ceux du `.env`           | utiliser `NODERED_USER` et `NODERED_PASSWORD` ; après modification du `.env`, exécuter `docker compose up -d --force-recreate nodered` |
| Port refusé sous Windows               | port réservé par le système                         | modifier le port de gauche dans `docker-compose.yml`, par exemple `"127.0.0.1:18800:1880"` |
| InfluxDB ne démarre pas                | mot de passe de moins de 8 caractères               | corriger le `.env`, puis exécuter `docker compose down -v` et relancer |
| Messages reçus en double ou en triple | `allow_duplicate_messages` activé par défaut dans les versions récentes de Mosquitto | la ligne `allow_duplicate_messages false` figure dans `mosquitto.conf` ; puis `docker compose up -d --force-recreate mosquitto` |
| Une nouvelle salle n'apparaît pas      | `flows.json` non régénéré ou Node-RED non redémarré | régénérer `flows.json` (section 6), puis `docker compose restart nodered` |

## 17. Limites et perspectives

- Les courbes du tableau de bord sont conservées en mémoire et repartent de zéro après un redémarrage ; l'historique complet reste disponible dans InfluxDB.
- Un compte MQTT unique est partagé par les services ; des comptes distincts avec des règles d'accès par topic (ACL) renforceraient la sécurité.
- Les seuils sont définis dans le code ; les rendre modifiables depuis l'interface constitue une extension possible.
- Autres pistes d'amélioration : statistiques par salle et par période, comparaison des salles, chiffrement TLS du broker, visualisation avec Grafana, remplacement des objets simulés par de véritables capteurs.
