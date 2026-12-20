"""Objets IoT simulés : capteurs (température, humidité, CO2) et ventilation de 4 salles."""
import json
import os
import random
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

BROKER = os.getenv("MQTT_HOST", "localhost")
PORT = int(os.getenv("MQTT_PORT", "1883"))
INTERVALLE = 5  # secondes entre deux mesures
CO2_MAX = 4990.0  # limite haute du capteur simulé (la passerelle rejette au-delà de 5000 ppm)

# t_base dépend de l'exposition : sud > est > nord
SALLES = {
    "salle1":  {"occupation": 20, "t_base": 24, "temperature": 22.0, "humidite": 45.0, "co2": 600.0, "ventilation": "OFF"},
    "bureau1": {"occupation": 2,  "t_base": 20, "temperature": 20.0, "humidite": 42.0, "co2": 500.0, "ventilation": "OFF"},
    "labo1":   {"occupation": 10, "t_base": 22, "temperature": 21.0, "humidite": 44.0, "co2": 550.0, "ventilation": "OFF"},
    "amphi1":  {"occupation": 30, "t_base": 23, "temperature": 21.0, "humidite": 44.0, "co2": 550.0, "ventilation": "OFF"},
}


def maintenant():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def evoluer(s):
    """Fait évoluer les valeurs d'une salle selon l'occupation et la ventilation."""
    aeree = s["ventilation"] == "ON"
    t_cible = s["t_base"] + s["occupation"] * 0.1 - (3 if aeree else 0)
    h_cible = 40 + s["occupation"] * 0.4 - (8 if aeree else 0)
    s["temperature"] += (t_cible - s["temperature"]) * 0.1 + random.uniform(-0.2, 0.2)
    s["humidite"] += (h_cible - s["humidite"]) * 0.1 + random.uniform(-0.5, 0.5)
    evacuation = 0.25 if aeree else 0.02
    s["co2"] += s["occupation"] * 3 - (s["co2"] - 420) * evacuation + random.uniform(-10, 10)
    s["co2"] = min(s["co2"], CO2_MAX)  # le capteur sature : la mesure reste dans sa plage (300 à 5000 ppm)


def publier_etat(client, salle):
    message = {"id": f"{salle}-ventilation", "timestamp": maintenant(), "etat": SALLES[salle]["ventilation"]}
    client.publish(f"campus/{salle}/ventilation/etat", json.dumps(message), qos=1, retain=True)


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code != 0:
        print(f"Connexion refusée : {reason_code}")
        return
    print("Connecté au broker")
    client.subscribe("campus/+/ventilation/commande", qos=1)
    client.subscribe("campus/+/simulation", qos=1)  # pour la démonstration
    for salle in SALLES:
        publier_etat(client, salle)


def on_message(client, userdata, msg):
    try:
        parties = msg.topic.split("/")
        salle = parties[1]
        data = json.loads(msg.payload)
        if parties[2] == "simulation":
            SALLES[salle]["occupation"] = max(0, int(data["occupation"]))
            print(f"{salle} : occupation = {SALLES[salle]['occupation']}")
        else:
            action = data["action"]
            if action not in ("ON", "OFF"):
                raise ValueError(f"action inconnue : {action}")
            SALLES[salle]["ventilation"] = action
            publier_etat(client, salle)
            print(f"{salle} : ventilation {action}")
    except (ValueError, KeyError, TypeError) as erreur:
        # Un message invalide ne doit pas arrêter le système
        print(f"Message ignoré sur {msg.topic} : {erreur!r}")


def main():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="simulateur")
    client.username_pw_set(os.environ["MQTT_USER"], os.environ["MQTT_PASSWORD"])
    client.on_connect = on_connect
    client.on_message = on_message

    while True:  # attendre que le broker soit disponible
        try:
            client.connect(BROKER, PORT)
            break
        except OSError:
            print("Broker indisponible, nouvel essai dans 3 s")
            time.sleep(3)

    client.loop_start()  # la reconnexion est ensuite automatique
    while True:
        for salle, s in SALLES.items():
            evoluer(s)
            mesure = {
                "id": salle,
                "timestamp": maintenant(),
                "temperature": round(s["temperature"], 1),
                "humidite": round(s["humidite"], 1),
                "co2": round(s["co2"]),
            }
            client.publish(f"campus/{salle}/mesures", json.dumps(mesure))
        time.sleep(INTERVALLE)


if __name__ == "__main__":
    main()
