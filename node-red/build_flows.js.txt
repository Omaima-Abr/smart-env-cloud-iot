// Génère flows.json (lancer : node build_flows.js)
const fs = require("fs");

const validerMesure = `
const salle = msg.topic.split("/")[1];
let d;
try { d = JSON.parse(msg.payload.toString()); }
catch (e) { return [null, { payload: { salle, erreur: "JSON invalide" } }]; }

// Champs et plages physiquement possibles
const limites = { temperature: [-10, 60], humidite: [0, 100], co2: [300, 5000] };
for (const [champ, [min, max]] of Object.entries(limites)) {
    const v = d[champ];
    if (typeof v !== "number" || !isFinite(v) || v < min || v > max) {
        return [null, { payload: { salle, erreur: "champ invalide : " + champ, valeur: v } }];
    }
}

// Moyenne glissante sur les 3 dernières mesures (lisse le bruit des capteurs)
const histo = flow.get("histo_" + salle) || [];
histo.push({ temperature: d.temperature, humidite: d.humidite, co2: d.co2 });
if (histo.length > 3) histo.shift();
flow.set("histo_" + salle, histo);
const moy = champ => histo.reduce((s, m) => s + m[champ], 0) / histo.length;

return [{
    topic: "plateforme/" + salle + "/mesures",
    payload: {
        id: salle,
        timestamp: d.timestamp || new Date().toISOString(),
        temperature: Math.round(moy("temperature") * 10) / 10,
        humidite: Math.round(moy("humidite") * 10) / 10,
        co2: Math.round(moy("co2")),
        brut: { temperature: d.temperature, humidite: d.humidite, co2: d.co2 }
    }
}, null];
`;

const validerCommande = `
const salle = msg.topic.split("/")[1];
let d;
try { d = JSON.parse(msg.payload.toString()); }
catch (e) { return [null, { payload: { salle, erreur: "commande : JSON invalide" } }]; }

const salles = ["salle1", "bureau1", "labo1", "amphi1"];
if (!salles.includes(salle)) {
    return [null, { payload: { salle, erreur: "salle inconnue" } }];
}
if (d.action !== "ON" && d.action !== "OFF") {
    return [null, { payload: { salle, erreur: "action invalide", valeur: d.action } }];
}
// Message relayé vers l'actionneur : identifiant de la salle, horodatage et valeur
const cmd = { id: salle, timestamp: new Date().toISOString(), action: d.action };
if (d.source) cmd.source = d.source;
return [{ topic: "campus/" + salle + "/ventilation/commande", payload: cmd }, null];
`;

const relaisEtat = `
const salle = msg.topic.split("/")[1];
return { topic: "plateforme/" + salle + "/ventilation/etat", payload: msg.payload.toString() };
`;

const erreurs = `
msg.topic = "plateforme/erreurs";
msg.payload = Object.assign({ timestamp: new Date().toISOString() }, msg.payload);
return msg;
`;

const broker = "broker";
const flows = [
  { id: "tab1", type: "tab", label: "Passerelle", disabled: false, info: "" },
  { id: broker, type: "mqtt-broker", name: "Mosquitto", broker: "mosquitto", port: "1883",
    clientid: "nr-passerelle", autoConnect: true, usetls: false, protocolVersion: "4",
    keepalive: "60", cleansession: true },

  // 1. Mesures : valider, lisser, republier
  { id: "c1", type: "comment", z: "tab1", name: "1. Mesures : campus -> plateforme", info: "", x: 190, y: 40, wires: [] },
  { id: "in_m", type: "mqtt in", z: "tab1", name: "", topic: "campus/+/mesures", qos: "0", datatype: "utf8", broker, x: 150, y: 90, wires: [["f_m"]] },
  { id: "f_m", type: "function", z: "tab1", name: "Valider et lisser", func: validerMesure, outputs: 2, x: 370, y: 90, wires: [["json_m"], ["f_err"]] },
  { id: "json_m", type: "json", z: "tab1", name: "", property: "payload", action: "str", pretty: false, x: 560, y: 70, wires: [["out_m"]] },
  { id: "out_m", type: "mqtt out", z: "tab1", name: "", topic: "", qos: "0", retain: "false", broker, x: 730, y: 70, wires: [] },

  // 2. Commandes : valider et relayer vers les actionneurs
  { id: "c2", type: "comment", z: "tab1", name: "2. Commandes : plateforme -> campus", info: "", x: 190, y: 180, wires: [] },
  { id: "in_c", type: "mqtt in", z: "tab1", name: "", topic: "plateforme/+/ventilation/commande", qos: "1", datatype: "utf8", broker, x: 190, y: 230, wires: [["f_c"]] },
  { id: "f_c", type: "function", z: "tab1", name: "Valider la commande", func: validerCommande, outputs: 2, x: 440, y: 230, wires: [["json_c"], ["f_err"]] },
  { id: "json_c", type: "json", z: "tab1", name: "", property: "payload", action: "str", pretty: false, x: 630, y: 210, wires: [["out_c"]] },
  { id: "out_c", type: "mqtt out", z: "tab1", name: "", topic: "", qos: "1", retain: "false", broker, x: 790, y: 210, wires: [] },

  // 3. États : relayer l'état des ventilations
  { id: "c3", type: "comment", z: "tab1", name: "3. États : campus -> plateforme", info: "", x: 180, y: 320, wires: [] },
  { id: "in_e", type: "mqtt in", z: "tab1", name: "", topic: "campus/+/ventilation/etat", qos: "1", datatype: "utf8", broker, x: 180, y: 370, wires: [["f_e"]] },
  { id: "f_e", type: "function", z: "tab1", name: "Relayer l'état", func: relaisEtat, outputs: 1, x: 400, y: 370, wires: [["out_e"]] },
  { id: "out_e", type: "mqtt out", z: "tab1", name: "", topic: "", qos: "1", retain: "true", broker, x: 590, y: 370, wires: [] },

  // 4. Erreurs
  { id: "c4", type: "comment", z: "tab1", name: "4. Messages rejetés", info: "", x: 150, y: 450, wires: [] },
  { id: "f_err", type: "function", z: "tab1", name: "Journaliser l'erreur", func: erreurs, outputs: 1, x: 400, y: 500, wires: [["json_err"]] },
  { id: "json_err", type: "json", z: "tab1", name: "", property: "payload", action: "str", pretty: false, x: 590, y: 500, wires: [["out_err", "dbg_err"]] },
  { id: "out_err", type: "mqtt out", z: "tab1", name: "", topic: "", qos: "0", retain: "false", broker, x: 760, y: 480, wires: [] },
  { id: "dbg_err", type: "debug", z: "tab1", name: "Erreurs", active: true, tosidebar: true, console: true, tostatus: false, complete: "payload", targetType: "msg", x: 750, y: 530, wires: [] },
];

// ===================== PARTIE 4 : PLATEFORME (règles) =====================
const evaluerSalle = `
// --- Seuils (voir la conception, partie 1) ---
const SEUIL_ON = 1000, SEUIL_OFF = 800, DELAI_RENVOI_MS = 15000;
const NIVEAUX = ["normal", "attention", "critique"];

const m = msg.payload;
const salle = m.id;

// Niveau de chaque mesure : 0 = normal, 1 = attention, 2 = critique
const niv = {
    temperature: (m.temperature < 15 || m.temperature > 30) ? 2 : (m.temperature < 18 || m.temperature > 26) ? 1 : 0,
    humidite:    (m.humidite < 20 || m.humidite > 70) ? 2 : (m.humidite < 30 || m.humidite > 60) ? 1 : 0,
    co2:         m.co2 > 1500 ? 2 : m.co2 >= 1000 ? 1 : 0
};
const pire = Math.max(niv.temperature, niv.humidite, niv.co2);
const etat = NIVEAUX[pire];
const causes = Object.keys(niv).filter(k => niv[k] === pire && pire > 0);

// 1) État de la salle
const msgEtat = {
    topic: "plateforme/" + salle + "/etat_salle",
    payload: {
        id: salle, timestamp: m.timestamp, etat: etat, causes: causes,
        niveaux: { temperature: NIVEAUX[niv.temperature], humidite: NIVEAUX[niv.humidite], co2: NIVEAUX[niv.co2] }
    }
};

// 2) Régulation de la ventilation avec hystérésis (ON > 1000 ppm, OFF < 800 ppm)
let msgCmd = null;
const ventilation = flow.get("vent_" + salle);          // dernier état confirmé par l'actionneur
const attente = flow.get("attente_" + salle);           // commande envoyée, pas encore confirmée
let action = null;
const mode = flow.get("mode_" + salle) || "auto";       // "manuel" : l'opérateur pilote la ventilation
if (mode === "auto") {
    if (m.co2 > SEUIL_ON && ventilation !== "ON") action = "ON";
    if (m.co2 < SEUIL_OFF && ventilation !== "OFF") action = "OFF";
}
if (action) {
    const dejaEnvoyee = attente && attente.action === action && (Date.now() - attente.t) < DELAI_RENVOI_MS;
    if (!dejaEnvoyee) {
        flow.set("attente_" + salle, { action: action, t: Date.now() });
        msgCmd = { topic: "plateforme/" + salle + "/ventilation/commande", payload: { id: salle, timestamp: new Date().toISOString(), action: action, source: "auto", co2: m.co2 } };
    }
}

// 3) Alertes : seulement aux changements d'état vers/depuis "critique"
let msgAlerte = null;
const precedent = flow.get("etat_" + salle);
flow.set("etat_" + salle, etat);
if (etat === "critique" && precedent !== "critique") {
    msgAlerte = { topic: "plateforme/alertes", payload: {
        timestamp: m.timestamp, salle: salle, niveau: "critique", causes: causes,
        message: salle + " : état critique (" + causes.join(", ") + ") - CO2 " + m.co2 + " ppm, " + m.temperature + " °C, " + m.humidite + " %" } };
} else if (precedent === "critique" && etat !== "critique") {
    msgAlerte = { topic: "plateforme/alertes", payload: {
        timestamp: m.timestamp, salle: salle, niveau: "info", causes: [],
        message: salle + " : retour sous le seuil critique (" + etat + ")" } };
}
return [msgEtat, msgCmd, msgAlerte];
`;

const memoriserVentilation = `
// Mémorise l'état réel de la ventilation (confirmé par l'actionneur)
const salle = msg.topic.split("/")[1];
let d;
try { d = JSON.parse(msg.payload.toString()); } catch (e) { return null; }
if (d.etat !== "ON" && d.etat !== "OFF") return null;
flow.set("vent_" + salle, d.etat);
const attente = flow.get("attente_" + salle);
if (attente && attente.action === d.etat) flow.set("attente_" + salle, null);
return null;
`;

const memoriserMode = `
const salle = msg.topic.split("/")[1];
let d;
try { d = JSON.parse(msg.payload.toString()); } catch (e) { return null; }
if (d.mode !== "auto" && d.mode !== "manuel") return null;
flow.set("mode_" + salle, d.mode);
return null;
`;

const parseMesure = `
try { msg.payload = JSON.parse(msg.payload.toString()); } catch (e) { return null; }
return msg;
`;

flows.push(
  { id: "tab2", type: "tab", label: "Plateforme", disabled: false, info: "Règles métier : état des salles, régulation, alertes" },

  { id: "p_c1", type: "comment", z: "tab2", name: "Règles : état de salle, ventilation automatique, alertes", info: "", x: 260, y: 40, wires: [] },
  { id: "p_in_m", type: "mqtt in", z: "tab2", name: "", topic: "plateforme/+/mesures", qos: "0", datatype: "utf8", broker, x: 160, y: 100, wires: [["p_parse"]] },
  { id: "p_parse", type: "function", z: "tab2", name: "Lire la mesure", func: parseMesure, outputs: 1, x: 360, y: 100, wires: [["p_regles"]] },
  { id: "p_regles", type: "function", z: "tab2", name: "Règles", func: evaluerSalle, outputs: 3, x: 540, y: 100, wires: [["p_out_etat"], ["p_out_cmd"], ["p_out_alerte", "p_dbg_alerte"]] },
  { id: "p_out_etat", type: "mqtt out", z: "tab2", name: "état de salle", topic: "", qos: "1", retain: "true", broker, x: 760, y: 70, wires: [] },
  { id: "p_out_cmd", type: "mqtt out", z: "tab2", name: "commande", topic: "", qos: "1", retain: "false", broker, x: 750, y: 120, wires: [] },
  { id: "p_out_alerte", type: "mqtt out", z: "tab2", name: "alertes", topic: "", qos: "1", retain: "false", broker, x: 750, y: 170, wires: [] },
  { id: "p_dbg_alerte", type: "debug", z: "tab2", name: "Alertes", active: true, tosidebar: true, console: true, tostatus: false, complete: "payload", targetType: "msg", x: 750, y: 220, wires: [] },

  { id: "p_c2", type: "comment", z: "tab2", name: "Suivi de l'état réel des ventilations", info: "", x: 200, y: 300, wires: [] },
  { id: "p_in_e", type: "mqtt in", z: "tab2", name: "", topic: "plateforme/+/ventilation/etat", qos: "1", datatype: "utf8", broker, x: 190, y: 350, wires: [["p_mem"]] },
  { id: "p_mem", type: "function", z: "tab2", name: "Mémoriser l'état", func: memoriserVentilation, outputs: 1, x: 420, y: 350, wires: [[]] },

  { id: "p_c3", type: "comment", z: "tab2", name: "Mode de chaque salle (auto / manuel)", info: "", x: 200, y: 420, wires: [] },
  { id: "p_in_mode", type: "mqtt in", z: "tab2", name: "", topic: "plateforme/+/mode", qos: "1", datatype: "utf8", broker, x: 180, y: 470, wires: [["p_mode"]] },
  { id: "p_mode", type: "function", z: "tab2", name: "Mémoriser le mode", func: memoriserMode, outputs: 1, x: 410, y: 470, wires: [[]] }
);


// ===================== PARTIE 5 : STOCKAGE (InfluxDB) =====================
const versLigne = `
// Convertit un message MQTT de la plateforme en ligne "line protocol" InfluxDB
const ORG = "campus", BUCKET = "smart_env";
const parties = msg.topic.split("/");           // ["plateforme", salle, type, ...]
let d;
try { d = JSON.parse(msg.payload.toString()); } catch (e) { return null; }

const tag = v => String(v === undefined || v === null || v === "" ? "inconnu" : v).replace(/[ ,=]/g, "\\\\$&");
const chaine = v => '"' + String(v).replace(/\\\\/g, "\\\\\\\\").replace(/"/g, '\\\\"') + '"';
const nombre = v => (typeof v === "number" && isFinite(v)) ? String(v) : null;
const t = Date.parse(d.timestamp);
const secondes = isFinite(t) ? Math.floor(t / 1000) : Math.floor(Date.now() / 1000);

let ligne = null;
const salle = parties[1];
const type = parties[2];
const NIVEAU = { normal: 0, attention: 1, critique: 2 };

if (parties.length === 3 && type === "mesures") {
    const champs = ["temperature", "humidite", "co2"].map(c => nombre(d[c]) === null ? null : c + "=" + nombre(d[c])).filter(x => x);
    if (champs.length === 3) ligne = "mesures,salle=" + tag(salle) + " " + champs.join(",") + " " + secondes;
} else if (parties.length === 3 && type === "etat_salle") {
    if (d.etat in NIVEAU) ligne = "etat_salle,salle=" + tag(salle) + " etat=" + chaine(d.etat) + ",niveau=" + NIVEAU[d.etat] + "i " + secondes;
} else if (parties.length === 4 && type === "ventilation" && parties[3] === "etat") {
    if (d.etat === "ON" || d.etat === "OFF") ligne = "ventilation,salle=" + tag(salle) + " etat=" + chaine(d.etat) + ",actif=" + (d.etat === "ON" ? 1 : 0) + "i " + secondes;
} else if (parties.length === 4 && type === "ventilation" && parties[3] === "commande") {
    if (d.action === "ON" || d.action === "OFF") {
        let champs = "action=" + chaine(d.action);
        if (nombre(d.co2) !== null) champs += ",co2=" + nombre(d.co2);
        ligne = "commandes,salle=" + tag(salle) + ",source=" + tag(d.source || "manuel") + " " + champs + " " + Math.floor(Date.now() / 1000);
    }
} else if (parties.length === 2 && parties[1] === "alertes") {
    if (d.message) ligne = "alertes,salle=" + tag(d.salle) + ",niveau=" + tag(d.niveau) + " message=" + chaine(d.message) + " " + secondes;
} else if (parties.length === 2 && parties[1] === "erreurs") {
    if (d.erreur) ligne = "erreurs,salle=" + tag(d.salle) + " erreur=" + chaine(d.erreur) + " " + secondes;
}
if (!ligne) return null;

msg.url = "http://influxdb:8086/api/v2/write?org=" + ORG + "&bucket=" + BUCKET + "&precision=s";
msg.method = "POST";
msg.headers = { "Authorization": "Token " + env.get("INFLUX_TOKEN"), "Content-Type": "text/plain; charset=utf-8" };
msg.payload = ligne;
return msg;
`;

const verifierEcriture = `
// InfluxDB répond 204 quand l'écriture réussit
if (msg.statusCode !== 204) {
    node.warn("InfluxDB : écriture refusée (" + msg.statusCode + ") " + msg.payload);
}
return null;
`;

flows.push(
  { id: "tab3", type: "tab", label: "Stockage", disabled: false, info: "Enregistre dans InfluxDB tout ce que publie la plateforme" },
  { id: "s_c1", type: "comment", z: "tab3", name: "Plateforme (MQTT) -> InfluxDB", info: "", x: 200, y: 40, wires: [] },
  { id: "s_in", type: "mqtt in", z: "tab3", name: "", topic: "plateforme/#", qos: "1", datatype: "utf8", broker, x: 150, y: 100, wires: [["s_ligne"]] },
  { id: "s_ligne", type: "function", z: "tab3", name: "Ligne InfluxDB", func: versLigne, outputs: 1, x: 340, y: 100, wires: [["s_http"]] },
  { id: "s_http", type: "http request", z: "tab3", name: "Écrire dans InfluxDB", method: "use", ret: "txt", paytoqs: "ignore", url: "", tls: "", persist: false, proxy: "", insecureHTTPParser: false, authType: "", senderr: false, headers: [], x: 540, y: 100, wires: [["s_verif"]] },
  { id: "s_verif", type: "function", z: "tab3", name: "Vérifier l'écriture", func: verifierEcriture, outputs: 1, x: 760, y: 100, wires: [[]] }
);


// ===================== PARTIE 6 : APPLICATION (Dashboard 2.0) =====================
const agregat = `
// Regroupe tout ce que l'on sait d'une salle et l'envoie à sa carte
const NOMS = { salle1: "Salle de cours", bureau1: "Bureau", labo1: "Laboratoire", amphi1: "Amphithéâtre" };
const salle = msg.topic.split("/")[1];
if (!(salle in NOMS)) return null;
let d;
try { d = JSON.parse(msg.payload.toString()); } catch (e) { return null; }

const s = flow.get("ui_" + salle) || { id: salle, nom: NOMS[salle], mode: "auto" };
const sujet = msg.topic.split("/").slice(2).join("/");
if (sujet === "mesures") { s.t = d.temperature; s.h = d.humidite; s.co2 = d.co2; s.heure = String(d.timestamp || "").substring(11, 19); }
else if (sujet === "etat_salle") { s.etat = d.etat; s.niveaux = d.niveaux; }
else if (sujet === "ventilation/etat") { s.vent = d.etat; }
else if (sujet === "mode") { s.mode = d.mode === "manuel" ? "manuel" : "auto"; }
else return null;
flow.set("ui_" + salle, s);

const sorties = [null, null, null, null];
sorties[Object.keys(NOMS).indexOf(salle)] = { payload: JSON.parse(JSON.stringify(s)) };
return sorties;
`;

const commandesUI = `
// Actions de l'opérateur -> MQTT. Sortie 1 : mode (conservé). Sortie 2 : commande de ventilation.
const salle = msg.salle;
if (!["salle1", "bureau1", "labo1", "amphi1"].includes(salle)) return [null, null];

if (msg.topic === "mode" && (msg.payload === "auto" || msg.payload === "manuel")) {
    return [{ topic: "plateforme/" + salle + "/mode", payload: { id: salle, mode: msg.payload, timestamp: new Date().toISOString() } }, null];
}
if (msg.topic === "commande" && (msg.payload === "ON" || msg.payload === "OFF")) {
    const etat = flow.get("ui_" + salle) || {};
    if (etat.mode !== "manuel") return [null, null];     // commande manuelle refusée en mode automatique
    return [null, { topic: "plateforme/" + salle + "/ventilation/commande", payload: { id: salle, timestamp: new Date().toISOString(), action: msg.payload, source: "manuel" } }];
}
return [null, null];
`;

const courbes = `
// Une série par salle : sortie 1 = CO2, sortie 2 = température
let d;
try { d = JSON.parse(msg.payload.toString()); } catch (e) { return null; }
const salle = msg.topic.split("/")[1];
return [{ topic: salle, payload: d.co2 }, { topic: salle, payload: d.temperature }];
`;

const alertesUI = `
let d;
try { d = JSON.parse(msg.payload.toString()); } catch (e) { return null; }
const liste = flow.get("alertes_ui") || [];
liste.unshift({ heure: String(d.timestamp || "").substring(11, 19), salle: d.salle, niveau: d.niveau, message: d.message });
const gardees = liste.slice(0, 8);
flow.set("alertes_ui", gardees);
return { payload: gardees };
`;

const carteSalle = `
<template>
  <div v-if="msg && msg.payload" style="width:100%">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
      <div>
        <div style="font-size:1.2em;font-weight:600">{{ msg.payload.nom }}</div>
        <div style="opacity:.6;font-size:.8em">{{ msg.payload.id }} - mesure de {{ msg.payload.heure || '?' }} UTC</div>
      </div>
      <v-chip :color="couleur(msg.payload.etat)" label><strong>{{ (msg.payload.etat || 'inconnu').toUpperCase() }}</strong></v-chip>
    </div>
    <div style="display:flex;gap:8px;margin-bottom:10px">
      <div v-for="m in mesures()" :key="m.label" :style="{flex:1,border:'1px solid #d9d9e0',borderRadius:'6px',padding:'6px',textAlign:'center',background:fond(m.niveau)}">
        <div style="font-size:.75em;opacity:.7">{{ m.label }}</div>
        <div style="font-size:1.3em;font-weight:600">{{ m.valeur }}</div>
      </div>
    </div>
    <div style="margin-bottom:10px">
      Ventilation :
      <v-chip size="small" label :color="msg.payload.vent === 'ON' ? 'blue' : 'grey'"><strong>{{ msg.payload.vent || '?' }}</strong></v-chip>
      <span style="margin-left:8px;opacity:.7;font-size:.85em">mode {{ msg.payload.mode }}</span>
    </div>
    <div style="display:flex;gap:6px;flex-wrap:wrap">
      <v-btn size="small" :color="msg.payload.mode === 'auto' ? 'primary' : undefined" :variant="msg.payload.mode === 'auto' ? 'flat' : 'outlined'" @click="send({topic:'mode', salle: msg.payload.id, payload:'auto'})">Auto</v-btn>
      <v-btn size="small" :color="msg.payload.mode === 'manuel' ? 'primary' : undefined" :variant="msg.payload.mode === 'manuel' ? 'flat' : 'outlined'" @click="send({topic:'mode', salle: msg.payload.id, payload:'manuel'})">Manuel</v-btn>
      <v-btn size="small" variant="outlined" :disabled="msg.payload.mode !== 'manuel'" @click="send({topic:'commande', salle: msg.payload.id, payload:'ON'})">Ventilation ON</v-btn>
      <v-btn size="small" variant="outlined" :disabled="msg.payload.mode !== 'manuel'" @click="send({topic:'commande', salle: msg.payload.id, payload:'OFF'})">Ventilation OFF</v-btn>
    </div>
  </div>
  <div v-else style="opacity:.6">En attente des données...</div>
</template>

<script>
export default {
  methods: {
    couleur(e) { return e === 'normal' ? 'green' : e === 'attention' ? 'orange' : e === 'critique' ? 'red' : 'grey' },
    fond(n) { return n === 'critique' ? '#ffebee' : n === 'attention' ? '#fff3e0' : n === 'normal' ? '#e8f5e9' : '#f5f5f5' },
    mesures() {
      const p = this.msg.payload, n = p.niveaux || {}
      const f = v => (v === undefined || v === null) ? '-' : v
      return [
        { label: 'Température', valeur: f(p.t) + ' °C', niveau: n.temperature },
        { label: 'Humidité', valeur: f(p.h) + ' %', niveau: n.humidite },
        { label: 'CO2', valeur: f(p.co2) + ' ppm', niveau: n.co2 }
      ]
    }
  }
}
</script>
`;

const tableAlertes = `
<template>
  <div style="width:100%">
    <div v-if="!msg || !msg.payload || msg.payload.length === 0" style="opacity:.6">Aucune alerte pour le moment.</div>
    <table v-else style="width:100%;border-collapse:collapse">
      <thead><tr style="text-align:left;border-bottom:1px solid #d9d9e0"><th style="padding:4px">Heure (UTC)</th><th>Salle</th><th>Niveau</th><th>Message</th></tr></thead>
      <tbody>
        <tr v-for="(a, i) in msg.payload" :key="i" style="border-bottom:1px solid #eee">
          <td style="padding:4px">{{ a.heure }}</td>
          <td>{{ a.salle }}</td>
          <td><v-chip size="x-small" label :color="a.niveau === 'critique' ? 'red' : 'green'">{{ a.niveau }}</v-chip></td>
          <td>{{ a.message }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
`;

const chart = (id, label, ypos, wiresFrom, ymin, ymax, ordre) => ({
  id, type: "ui-chart", z: "tab4", group: "d_g_courbes", name: "", label, order: ordre, chartType: "line",
  category: "topic", categoryType: "msg", xAxisLabel: "", xAxisProperty: "", xAxisPropertyType: "timestamp",
  xAxisType: "time", xAxisFormat: "{HH}:{mm}:{ss}", xAxisFormatType: "auto", xmin: "", xmax: "",
  yAxisLabel: "", yAxisProperty: "payload", yAxisPropertyType: "msg", ymin, ymax, bins: 10, action: "append",
  stackSeries: false, pointShape: "false", pointRadius: 0, showLegend: true, removeOlder: 30, removeOlderUnit: "60",
  removeOlderPoints: "", colors: ["#0095FF", "#FF7F0E", "#2CA02C", "#A347E1"], textColor: ["#666666"], textColorDefault: true,
  gridColor: ["#e5e5e5"], gridColorDefault: true, width: 6, height: 7, className: "", interpolation: "linear",
  x: 800, y: ypos, wires: []
});

flows.push(
  { id: "tab4", type: "tab", label: "Application", disabled: false, info: "Tableau de bord (Dashboard 2.0)" },
  { id: "d_base", type: "ui-base", name: "Smart Environment", path: "/dashboard", appIcon: "", includeClientData: true,
    acceptsClientConfig: ["ui-notification", "ui-control"], showPathInSidebar: false, headerContent: "page",
    navigationStyle: "default", titleBarStyle: "default", showReconnectNotification: true, notificationDisplayTime: 1,
    showDisconnectNotification: true, allowInstall: false },
  { id: "d_theme", type: "ui-theme", name: "Thème", colors: { surface: "#ffffff", primary: "#0d74ce", bgPage: "#f4f6f9", groupBg: "#ffffff", groupOutline: "#d9d9e0" },
    sizes: { density: "default", pagePadding: "12px", groupGap: "12px", groupBorderRadius: "6px", widgetGap: "12px" } },
  { id: "d_page", type: "ui-page", name: "Supervision", ui: "d_base", path: "/", icon: "home", layout: "grid", theme: "d_theme",
    breakpoints: [
      { name: "Default", px: "0", sx: "3", sy: "3", cx: "3", cy: "3" },
      { name: "Tablet", px: "576", sx: "6", sy: "3", cx: "6", cy: "3" },
      { name: "Small Desktop", px: "768", sx: "9", sy: "3", cx: "9", cy: "3" },
      { name: "Desktop", px: "1024", sx: "12", sy: "3", cx: "12", cy: "3" }
    ], order: 1, className: "", visible: "true", disabled: "false" },
  { id: "d_g_salles", type: "ui-group", name: "Salles", page: "d_page", width: "12", height: "1", order: 1, showTitle: true, className: "", visible: "true", disabled: "false", groupType: "default" },
  { id: "d_g_courbes", type: "ui-group", name: "Historique (30 dernières minutes)", page: "d_page", width: "12", height: "1", order: 2, showTitle: true, className: "", visible: "true", disabled: "false", groupType: "default" },
  { id: "d_g_alertes", type: "ui-group", name: "Dernières alertes", page: "d_page", width: "12", height: "1", order: 3, showTitle: true, className: "", visible: "true", disabled: "false", groupType: "default" },

  { id: "d_c1", type: "comment", z: "tab4", name: "Données de la plateforme -> cartes des salles", info: "", x: 230, y: 40, wires: [] },
  { id: "d_in", type: "mqtt in", z: "tab4", name: "", topic: "plateforme/+/#", qos: "1", datatype: "utf8", broker, x: 150, y: 120, wires: [["d_agreg", "d_courbes"]] },
  { id: "d_agreg", type: "function", z: "tab4", name: "Regrouper par salle", func: agregat, outputs: 4, x: 370, y: 100, wires: [["d_card1"], ["d_card2"], ["d_card3"], ["d_card4"]] },
  { id: "d_card1", type: "ui-template", z: "tab4", group: "d_g_salles", name: "Carte salle1", order: 1, width: 4, height: 0, head: "", format: carteSalle, storeOutMessages: true, passthru: false, resendOnRefresh: true, templateScope: "local", className: "", x: 620, y: 70, wires: [["d_cmd"]] },
  { id: "d_card2", type: "ui-template", z: "tab4", group: "d_g_salles", name: "Carte bureau1", order: 2, width: 4, height: 0, head: "", format: carteSalle, storeOutMessages: true, passthru: false, resendOnRefresh: true, templateScope: "local", className: "", x: 620, y: 110, wires: [["d_cmd"]] },
  { id: "d_card3", type: "ui-template", z: "tab4", group: "d_g_salles", name: "Carte labo1", order: 3, width: 4, height: 0, head: "", format: carteSalle, storeOutMessages: true, passthru: false, resendOnRefresh: true, templateScope: "local", className: "", x: 620, y: 150, wires: [["d_cmd"]] },
  { id: "d_card4", type: "ui-template", z: "tab4", group: "d_g_salles", name: "Carte amphi1", order: 4, width: 4, height: 0, head: "", format: carteSalle, storeOutMessages: true, passthru: false, resendOnRefresh: true, templateScope: "local", className: "", x: 620, y: 190, wires: [["d_cmd"]] },

  { id: "d_cmd", type: "function", z: "tab4", name: "Actions de l'opérateur", func: commandesUI, outputs: 2, x: 870, y: 110, wires: [["d_out_mode"], ["d_out_cmd"]] },
  { id: "d_out_mode", type: "mqtt out", z: "tab4", name: "mode (conservé)", topic: "", qos: "1", retain: "true", broker, x: 1090, y: 90, wires: [] },
  { id: "d_out_cmd", type: "mqtt out", z: "tab4", name: "commande", topic: "", qos: "1", retain: "false", broker, x: 1070, y: 140, wires: [] },

  { id: "d_c2", type: "comment", z: "tab4", name: "Courbes et alertes", info: "", x: 150, y: 230, wires: [] },
  { id: "d_courbes", type: "function", z: "tab4", name: "Séparer les séries", func: "if (!msg.topic.endsWith('/mesures')) return null;\n" + courbes, outputs: 2, x: 370, y: 280, wires: [["d_ch_co2"], ["d_ch_temp"]] },
  chart("d_ch_co2", "CO2 (ppm)", 260, [], "", "", 1),
  chart("d_ch_temp", "Température (°C)", 300, [], "", "", 2),
  { id: "d_alert_f", type: "function", z: "tab4", name: "Dernières alertes", func: "if (msg.topic !== 'plateforme/alertes') return null;\n" + alertesUI, outputs: 1, x: 370, y: 380, wires: [["d_alert_t"]] },
  { id: "d_alert_t", type: "ui-template", z: "tab4", group: "d_g_alertes", name: "Alertes", order: 1, width: 12, height: 0, head: "", format: tableAlertes, storeOutMessages: true, passthru: false, resendOnRefresh: true, templateScope: "local", className: "", x: 620, y: 380, wires: [[]] }
);
// l'entrée MQTT alimente aussi la liste d'alertes
flows.find(n => n.id === "d_in").wires[0].push("d_alert_f");

// Une connexion MQTT par onglet. Avec une seule connexion partagée, les abonnements qui se chevauchent
// (plateforme/#, plateforme/+/#, plateforme/+/mesures...) font livrer chaque message en plusieurs
// exemplaires par le broker : les règles s'exécutaient trois fois et les alertes s'affichaient en double.
const BROKER_PAR_ONGLET = { tab1: "broker", tab2: "broker_plateforme", tab3: "broker_stockage", tab4: "broker_application" };
const CLIENTS = { broker_plateforme: "nr-plateforme", broker_stockage: "nr-stockage", broker_application: "nr-application" };
for (const n of flows) {
  if ((n.type === "mqtt in" || n.type === "mqtt out") && BROKER_PAR_ONGLET[n.z]) n.broker = BROKER_PAR_ONGLET[n.z];
}
const modele = flows.find(n => n.id === "broker");
Object.entries(CLIENTS).forEach(([id, clientid], i) => {
  flows.splice(2 + i, 0, Object.assign({}, modele, { id, name: "Mosquitto (" + clientid + ")", clientid }));
});

fs.writeFileSync("flows.json", JSON.stringify(flows, null, 2));
console.log("flows.json généré :", flows.length, "noeuds");
