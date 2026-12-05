# Advent of Code CLI

Outil CLI Python pour préparer chaque jour (input, sujet en FR, exemples auto) et tester/exécuter tes solutions.

## Setup

```bash
./aoc config <cookie_session>   # cookie 'session' sur adventofcode.com (F12 -> Cookies)
```

## Commandes

```bash
./aoc 3              # initialise 2026/day03/ (input.txt, sujet.md FR, examples.json, solution.py)
./aoc test 3         # teste part1 & part2 sur les exemples extraits (-p 1|2, -v, -f)
./aoc run 3          # exécute part1 & part2 sur input.txt (-e pour example.txt, -p 1|2)
./aoc sujet 3        # affiche / met à jour sujet.md en FR (ajoute l'Étape 2 dès qu'elle est débloquée)
./aoc examples 3     # affiche les exemples extraits (-f pour ré-extraire)
./aoc config         # affiche / modifie la config (-y, --provider, --model)
```

## Fichiers d'un jour

- `solution.py` : ton code (`part1(raw)` et `part2(raw)`)
- `input.txt` / `example.txt` : entrée réelle / premier exemple
- `sujet.md` : énoncé traduit en français
- `examples.json` : cas de test extraits automatiquement
