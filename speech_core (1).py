import os
import uuid
import time
import azure.cognitiveservices.speech as speechsdk
from dotenv import load_dotenv

# =========================================================
# CHARGER LES CLÉS AZURE DEPUIS config.env
# =========================================================
# Assure-toi que tu as un fichier "config.env" dans le même dossier
# avec :
# AZURE_SPEECH_KEY=...
# AZURE_SPEECH_REGION=...
load_dotenv("config.env")

SPEECH_KEY    = os.getenv("AZURE_SPEECH_KEY")
SPEECH_REGION = os.getenv("AZURE_SPEECH_REGION")

if not SPEECH_KEY or not SPEECH_REGION:
    raise RuntimeError("Clé Azure ou région manquante. Vérifie config.env")

# =========================================================
# CONFIG GLOBALE SPEECH (reconnue par Azure)
# =========================================================
speech_config_base = speechsdk.SpeechConfig(
    subscription=SPEECH_KEY,
    region=SPEECH_REGION
)
# Langue de reconnaissance (tu peux mettre "ar-TN", "en-US", etc. si tu veux)
speech_config_base.speech_recognition_language = "fr-FR"


# =========================================================
# 1) SPEECH TO TEXT (AUDIO -> TEXTE)
#    Mode continu = gère les silences, les phrases longues
# =========================================================
def transcrire_continu(audio_path: str) -> str:
    """
    Transcrit un fichier audio WAV (ou autre format supporté)
    en texte en utilisant la reconnaissance continue Azure.
    Gère plusieurs phrases, les pauses, etc.
    Retourne une seule string avec tout le texte reconnu.
    """
    # Source audio = ton fichier temporaire uploadé
    audio_input = speechsdk.AudioConfig(filename=audio_path)

    # Création du recognizer
    recognizer = speechsdk.SpeechRecognizer(
        speech_config=speech_config_base,
        audio_config=audio_input
    )

    # On va accumuler les morceaux de texte reconnus ici
    morceaux = []
    done = False

    # callback : quand Azure reconnait une portion de texte
    def on_recognized(evt):
        if evt.result.text:
            morceaux.append(evt.result.text)

    # callback : quand la session est stoppée / annulée
    def stop_cb(evt):
        nonlocal done
        done = True

    # On connecte les callbacks aux événements Azure
    recognizer.recognized.connect(on_recognized)
    recognizer.session_stopped.connect(stop_cb)
    recognizer.canceled.connect(stop_cb)

    print("🔊 Transcription (mode continu)…")
    recognizer.start_continuous_recognition()

    # On attend que Azure dise "c'est fini"
    # IMPORTANT: on dort un tout petit peu pour ne pas bloquer le CPU
    while not done:
        time.sleep(0.1)

    recognizer.stop_continuous_recognition()

    texte = " ".join(morceaux).strip()
    print("✅ Terminé.")
    return texte


# =========================================================
# (optionnel) VERSION RAPIDE POUR AUDIO COURT
#    -> 1 seule phrase, plus rapide mais pas multi-phrases
# =========================================================
def transcrire_rapide(audio_path: str) -> str:
    """
    Version rapide pour une seule phrase.
    Utilise recognize_once_async() (bloque jusqu'à résultat unique).
    """
    audio_input = speechsdk.AudioConfig(filename=audio_path)

    recognizer = speechsdk.SpeechRecognizer(
        speech_config=speech_config_base,
        audio_config=audio_input
    )

    print("🎙 Transcription (mode rapide)…")
    result = recognizer.recognize_once_async().get()

    if result.reason == speechsdk.ResultReason.RecognizedSpeech:
        texte = result.text.strip()
        print("✅ Terminé (rapide).")
        return texte
    else:
        print("⚠ Aucun texte reconnu en mode rapide.")
        return ""


# =========================================================
# 2) TEXT TO SPEECH (TEXTE -> AUDIO .WAV)
# =========================================================
def synthese_vocale(texte: str) -> str:
    """
    Prend une string en entrée et génère un fichier WAV
    avec une voix neurale Azure. Retourne le chemin du .wav.
    """
    if not texte.strip():
        raise ValueError("Texte vide")

    # Config synthèse vocale (peut être différente de speech_config_base)
    tts_config = speechsdk.SpeechConfig(
        subscription=SPEECH_KEY,
        region=SPEECH_REGION
    )

    # Choix de la voix. Tu peux changer pour une voix masculine par ex:
    #   fr-FR-HenriNeural
    #   fr-FR-AlainNeural
    #   ar-TN-HediNeural (si dispo dans ta région)
    tts_config.speech_synthesis_voice_name = "fr-FR-DeniseNeural"

    # Nom du fichier de sortie
    out_name = f"tts_{uuid.uuid4().hex}.wav"

    audio_out = speechsdk.audio.AudioOutputConfig(filename=out_name)

    synthesizer = speechsdk.SpeechSynthesizer(
        speech_config=tts_config,
        audio_config=audio_out
    )

    print(f"🗣 Synthèse vocale -> {out_name} ...")
    result = synthesizer.speak_text_async(texte).get()

    if result.reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
        raise RuntimeError("Échec de la synthèse vocale")

    print("✅ Audio généré.")
    return out_name
