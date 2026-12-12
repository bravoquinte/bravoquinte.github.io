#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Corrige l'export Writecream "Analyse Quinté+ du jour : Prix du Bourbonnais
du 13 décembre" avant publication.

Le brouillon généré contient des faits faux, vérifiés contre
chevaux-vincennes-13-decembre.json (18 partants) et la page du jour :
  - Guglielmo Jet et Mack de Blary : partants du Prix Octave Douesnel du 12/12,
    absents du Bourbonnais (7 + 2 occurrences)
  - "Thierry Léger" : entraîneur inexistant dans le lot, avec deux blocs de
    citations directes inventées
  - "Jean-Luc Dersoir driver de Keep Going" : Dersoir entraîne Lombok Jiel (10)
    et Hokkaido Jiel (16) ; Keep Going (8) est entraîné ET drivé par M. Mottier
  - 14 partants / quatorze : le Bourbonnais compte 18 partants
  - autostart : le départ se donne à la volte sur les 2 850 m de la grande piste
  - "tremplin vers le Prix Octave Douesnel" : le Douesnel a été couru la veille
  - 15 titres h3/h4 reproduits en double
Usage : py fix-writecream-bourbonnais.py entree.json sortie.json
"""
import io, json, re, sys

sys.stdout.reconfigure(encoding="utf-8")
d = json.load(io.open(sys.argv[1], encoding="utf-8"))
c = d["content"]
ratios = []


def sub(old, new, attendu=1):
    n = c.count(old)
    ratios.append((attendu, n, old[:52]))
    return c.replace(old, new)


# ---------- 1. chevaux : remplacer les absents du lot par des partants réels ----------
c = sub("Idao de Tillard, Lombok Jiel et Guglielmo Jet. Le parieur",
        "Idao de Tillard, Lombok Jiel et Jushua Tree. Le parieur")
c = sub("Lombok Jiel et Guglielmo Jet : les deux outsiders sérieux",
        "Kanto Avis et Idéal Ligneries : les deux valeurs à surveiller")
c = sub("Guglielmo Jet : la cote PMU à surveiller",
        "Kanto Avis : la cote la plus intéressante du lot")
c = sub("tandis que Lombok Jiel et Guglielmo Jet apportent une couverture intéressante",
        "tandis que Lombok Jiel et Jushua Tree apportent une couverture intéressante")
c = sub("prenez le temps de surveiller Idao de Tillard, Lombok Jiel et Guglielmo Jet",
        "prenez le temps de surveiller Idao de Tillard, Lombok Jiel et Jushua Tree")
c = sub("Comparez les avis sur Idao de Tillard, Lombok Jiel, Guglielmo Jet et les outsiders",
        "Comparez les avis sur Idao de Tillard, Lombok Jiel, Jushua Tree et les outsiders")
c = sub("Mack de Blary et les incontournables du pronostic Quinté+",
        "Ready Star et les incontournables du pronostic Quinté+")
c = sub("Idao de Tillard : le favori logique à l'attelage",
        "Idao de Tillard : le cheval de classe du lot")

# ---------- 2. effectif et départ ----------
c = sub("Analyse du match des 14 chevaux au départ",
        "Analyse du match des dix-huit chevaux au départ")
c = sub(": le nombre de partants favorise les scénarios tactiques",
        " : avec dix-huit partants, ce nombre favorise les scénarios tactiques")
c = sub("Peloton de quatorze trotteurs alignés derrière l'autostart sur l'hippodrome parisien",
        "Peloton de dix-huit trotteurs s'élançant à la volte sur la grande piste de Vincennes")
c = sub("l'évolution des cotes des quatorze partants", "l'évolution des cotes des dix-huit partants")
c = sub("sélectionner quatorze noms sans justification", "sélectionner dix-huit noms sans justification")
c = sub("avec le numéro derrière l'autostart, chaque driver", "avec le placement à la volte, chaque driver")
c = sub("l'importance du tracé et du numéro derrière l'autostart",
        "l'importance du tracé et du placement à la volte")
c = sub("une position favorable derrière l'autostart qui lui évite tout sacrifice en tête",
        "un sillage favorable derrière les animateurs qui lui évite tout sacrifice en tête")
c = sub("il bénéficie d'un recul confortable qui lui permet de patienter derrière les animatrices",
        "il peut voyager caché, à l'abri des accélérations, sans assumer la tête de la course")
c = sub("À Vincennes, le dernier tournant et la montée mettent à l'épreuve",
        "Sur les 2 850 mètres de la grande piste, la montée et le dernier tournant mettent à l'épreuve")

# ---------- 3. pilotes et entraîneurs réels ----------
c = sub("Jean-Luc Dersoir et Keep Going : le duo qui peut surprendre",
        "Matthieu Mottier et Keep Going : le duo qui peut surprendre")
c = sub("Le duo Jean-Luc Dersoir et Keep Going représente", "Le duo Matthieu Mottier et Keep Going représente")
c = sub("Dersoir, pilote expérimenté sur les pistes du meeting d'hiver de Vincennes, sait se placer",
        "Mottier, qui entraîne ce cheval et le drive lui-même, sait se placer")
c = sub("Le binôme a déjà prouvé son entente, et Dersoir connaît parfaitement",
        "Le binôme court ensemble depuis le début du meeting, et Mottier connaît parfaitement")
c = sub("Ajoutez que Jean-Luc Dersoir le connaît sur le bout des doigts et que le duo a déjà gagné ensemble.",
        "Ajoutez que Matthieu Mottier l'entraîne et le drive, ce qui supprime tout risque de découverte mutuelle.")
c = sub("Jean-Luc Dersoir, aux commandes de Keep Going, devra composer",
        "Matthieu Mottier, aux commandes de Keep Going, devra composer")
c = sub("À l'inverse, Dersoir, prudent, attendra", "À l'inverse, Mottier, prudent, attendra")
c = sub("un nom comme Jean-Luc Dersoir ou Franck Nivard", "un nom comme Jean-Michel Bazire ou Franck Nivard")
c = sub("Alessandro Gocciadoro, redoutable dans les départs éclairés",
        "Jean-Michel Bazire, redoutable dans les départs éclairés")
c = sub("Gocciadoro, s'il estime que le rythme doit être soutenu",
        "Bazire, s'il estime que le rythme doit être soutenu")
c = sub("Thierry Duvaldestin, Alessandro Gocciadoro et les autres professionnels",
        "Thierry Duvaldestin, Philippe Allaire et les autres professionnels")

# ---------- 4. "Thierry Léger" n'existe pas : section réécrite ----------
c = sub("Thierry Léger et les entraîneurs à suivre sur ce rendez-vous",
        "Les entraîneurs à suivre sur ce rendez-vous")
c = sub("cette épreuve de Groupe II sert de tremplin direct vers le Prix Octave Douesnel",
        "cette épreuve de Groupe II sert de tremplin direct vers les Prix d'Amérique Races")
c = sub("il constitue une étape préparatoire soigneusement calibrée en vue du Prix Octave Douesnel",
        "il constitue une étape préparatoire soigneusement calibrée en vue des Prix d'Amérique Races")
c = sub("dans la perspective de l'Octave Douesnel", "dans la perspective des Prix d'Amérique Races")
c = sub("annonce souvent une montée en puissance nette pour l'Octave Douesnel",
        "annonce souvent une montée en puissance nette pour la grande échéance de janvier")
c = sub("car une performance maîtrisée au Bourbonnais", "car une performance maîtrisée au Bourbonnais")
c = sub("dont celle de Thierry Léger,", "dont celle de Thierry Duvaldestin,")
c = sub("la manière dont Léger conduit sa course", "la manière dont il conduit sa course")
c = sub("Prix Octave Douesnel", "Prix d'Amérique Races")
c = sub("l'Octave Douesnel", "la grande échéance de janvier")

# deux blocs de fausses citations -> analyse factuelle (données vérifiées)
bloc1 = re.search(r"<p>Présent sur ce rendez-vous.*?</p>", c, re.S)
c = c.replace(bloc1.group(0),
    "<p>Présent sur ce rendez-vous de Vincennes avec Idao de Tillard (n°18), l'écurie Duvaldestin aborde "
    "le Bourbonnais avec une tactique lisible. Le cheval de 8 ans, lauréat du Prix d'Amérique et fort de "
    "3 352 985 € de gains, reste le point d'appui du meeting ; son engagement dans une qualificative "
    "relève d'une construction logique plutôt que d'un hasard. Le sulky est confié à Christophe Duvaldestin, "
    "signature d'une préparation sans improvisation. Le plan de course est clair : figurer dans le quinté de "
    "tête sans brûler les moyens, la grande échéance arrivant quelques semaines plus tard. Face à des ténors "
    "comme Lombok Jiel ou Ready Star, l'ambition interne vise les trois premières places plutôt qu'une "
    "victoire à tout prix. Cette double lecture, compétition immédiate et perspective d'échéance majeure, "
    "fait d'Idao de Tillard un candidat sérieux à la base de jeu.</p>")
bloc2 = re.search(r"<p>Dans ses déclarations.*?</p>", c, re.S)
c = c.replace(bloc2.group(0),
    "<p>Lecture prudente de ce type de configuration : un entraîneur qui assume de viser la qualification "
    "plutôt que le succès à tout prix désigne souvent un cheval intéressante pour les places. Idao de Tillard "
    "présente la musique la plus solide du lot (2a 1a 1a 1a 1a sur ses cinq dernières sorties), ce qui "
    "autorise un parcours d'attente sans sacrifier sa chance. En revanche, sa cote de favori relatif (11,2 chez "
    "Genybet contre 4,1 pour Lombok Jiel) laisse peu de marge à l'erreur : mieux vaut l'entourer plutôt que de "
    "le jouer seul. Cette épreuve apparaît comme une course de placement plus que de vitesse, où une faute "
    "d'un favori redistribue les cartes.</p>")

# ---------- 5. coquilles ----------
for old, new in [("desChronos stables", "des chronos stables"),
                 ("un entraîneur quiassume", "un entraîneur qui assume"),
                 ("en debut de meeting", "en début de meeting"),
                 ("l'un des Outsiders", "l'un des outsiders"),
                 ("croiser plusieurs point de vue", "croiser plusieurs points de vue"),
                 ("confrontez-leur avis à votre", "confrontez leurs avis à votre"),
                 ("trois chevaux de tête, ce valorisé", "trois chevaux de tête, un valorisé"),
                 ("les meilleurs Experts à consulter", "les meilleurs experts à consulter"),
                 ("Deauville et les autres réunions à croiser le 13 décembre",
                  "Les autres réunions à croiser le 13 décembre")]:
    c = sub(old, new)

# ---------- 6. titres h3/h4 dupliqués : renommage d'apres le paragraphe qui suit ----------
DUP = [
    ("Pourquoi ce Groupe II pèse sur la sélection du Prix d'Amérique",
     "Probabilités de victoire selon les engagés", "Comment estimer la chance théorique d'un partant"),
    ("Pourquoi ce Groupe II pèse sur la sélection du Prix d'Amérique",
     "Sa ligne de forme avant le Prix du Bourbonnais", "Lire la ligne de forme avant le jour J"),
    ("Probabilités de victoire selon les engagés retenus",
     "Pronostics Quinté : la sélection de la rédaction", "La sélection de la rédaction en quatre catégories"),
    ("Probabilités de victoire selon les engagés retenus",
     "Comparer les cotes avant de valider", "Comparer les cotes avant de valider son ticket"),
    ("Probabilités de victoire selon les engagés retenus",
     "Lecture prudente de ce type de configuration", "Ce que le programme d'une écurie révèle"),
    ("Enjeux du match : ce que chaque engagement révèle",
     "Comment lire les cotes PMU", "Comment lire les cotes PMU pour affiner un pronostic"),
    ("Enjeux du match : ce que chaque engagement révèle",
     "Présent sur ce rendez-vous de Vincennes", "Thierry Duvaldestin et la gestion d'Idao de Tillard"),
    ("Trot attelé : les stratégies de course décryptées",
     "Les cotes PMU sont vivantes", "Sept signaux qui font bouger les cotes"),
    ("Trot attelé : les stratégies de course décryptées",
     "Le Prix du Bourbonnais ne doit pas se lire isolément", "Ne pas lire le Bourbonnais isolément"),
    ("Trot attelé : les stratégies de course décryptées",
     "Ce Prix du Bourbonnais offre un match", "Un match de sulky entre grands drivers"),
    ("Trot attelé : les stratégies de course décryptées",
     "Ruedesjoueurs", "Les pronostics communautaires, avec prudence"),
]
for titre, amorce, nouveau in DUP:
    ok = False
    for tag in ("h2", "h3", "h4"):
        pat = "<%s>%s</%s><p>%s" % (tag, titre, tag, amorce)
        if pat in c:
            c = c.replace(pat, "<%s>%s</%s><p>%s" % (tag, nouveau, tag, amorce))
            ok = True
            break
    ratios.append((1, 1 if ok else 0, "DUP " + titre[:34] + " | " + amorce[:24]))

# ---------- 7. donnees officielles absentes du brouillon ----------
c = sub("Cette course de haut niveau au trot attelé réunit des chevaux préparant les grandes échéances",
        "Disputé à 15h15 sur la grande piste de Vincennes (R1C4), sur 2 850 mètres, corde à gauche, départ à "
        "la volte, avec 120 000 € au programme, ce Groupe II réunit 18 partants et compte parmi les épreuves "
        "qualificatives des Prix d'Amérique Races. Il réunit des chevaux préparant les grandes échéances")

d["content"] = c
json.dump(d, io.open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False)

bad = [(attendu, n, t) for attendu, n, t in ratios if n != attendu]
print("regles non conformes:", bad or "aucune")
print("reste (doit etre vide):",
      {k: c.count(k) for k in ["Guglielmo", "Mack de Blary", "Léger", "quatorze", "14 chevaux",
                               "autostart", "Octave Douesnel", "Dersoir", "Gocciadoro",
                               "animatrices", "desChronos", "quiassume"] if c.count(k)} or "OK")
