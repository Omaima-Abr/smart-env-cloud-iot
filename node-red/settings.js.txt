// Configuration Node-RED
//  - éditeur protégé par mot de passe (NODERED_USER / NODERED_PASSWORD du fichier .env)
//  - identifiants MQTT (MQTT_USER / MQTT_PASSWORD) injectés au démarrage : rien n'est écrit dans flows.json
const crypto = require("crypto");
const fs = require("fs");
const path = require("path");

let bcrypt;
try { bcrypt = require("bcryptjs"); }                                       // exécution locale
catch (e) { bcrypt = require("/usr/src/node-red/node_modules/bcryptjs"); }  // image Docker

// Aucun secret par défaut : si une variable manque dans .env, le service refuse de démarrer
for (const nom of ["MQTT_USER", "MQTT_PASSWORD", "NODERED_USER", "NODERED_PASSWORD", "NODERED_CREDENTIAL_SECRET", "INFLUX_TOKEN"]) {
    if (!process.env[nom]) throw new Error("Variable manquante dans .env : " + nom);
}
const secret = process.env.NODERED_CREDENTIAL_SECRET;

// Fichier d'identifiants chiffré (même format que Node-RED : AES-256-CTR)
function ecrireIdentifiants() {
    // une connexion MQTT par onglet Node-RED (voir build_flows.js) : mêmes identifiants pour toutes
    const identifiants = { user: process.env.MQTT_USER, password: process.env.MQTT_PASSWORD };
    const donnees = {};
    for (const id of ["broker", "broker_plateforme", "broker_stockage", "broker_application"]) donnees[id] = identifiants;
    const cle = crypto.createHash("sha256").update(secret).digest();
    const iv = crypto.randomBytes(16);
    const chiffre = crypto.createCipheriv("aes-256-ctr", cle, iv);
    const contenu = iv.toString("hex") + chiffre.update(JSON.stringify(donnees), "utf8", "base64") + chiffre.final("base64");
    fs.writeFileSync(path.join(__dirname, "flows_cred.json"), JSON.stringify({ "$": contenu }));
}
ecrireIdentifiants();

module.exports = {
    flowFile: "flows.json",
    credentialSecret: secret,
    adminAuth: {
        type: "credentials",
        users: [{
            username: process.env.NODERED_USER,
            password: bcrypt.hashSync(process.env.NODERED_PASSWORD, 8),
            permissions: "*"
        }]
    },
    // Le tableau de bord (/dashboard) demande aussi un identifiant : aucun accès anonyme
    httpNodeAuth: {
        user: process.env.NODERED_USER,
        pass: bcrypt.hashSync(process.env.NODERED_PASSWORD, 8)
    },
    uiPort: 1880,
    logging: { console: { level: "info", metrics: false, audit: false } }
};
