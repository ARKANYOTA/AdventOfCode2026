"""Advent of Code 2026 - Jour 06

https://adventofcode.com/2026/day/6
"""

from pathlib import Path

DAY_DIR = Path(__file__).parent

import math


def parse(raw: str) -> list[str]:
    """Nettoie et découpe le fichier d'entrée."""
    return raw.strip().splitlines()


def part1(raw: str):
    return None
    """Résout la partie 1 et retourne le résultat."""
    lines = parse(raw)

    ids = set()
    for line in lines:
        nb, voisins = line.split("-")[0], line.split("-")[1].split(",")
        ids.add(nb)
        for voisin in voisins:
            ids.add(voisin)

    graph = {i: set() for i in ids}
    for line in lines:
        nb, voisins = line.split("-")[0], line.split("-")[1].split(",")
        for voisin in voisins:
            graph[nb].add(voisin)
            graph[voisin].add(nb)

    coins = {k:v for k, v in graph.items() if len(v) == 2}
    bords = {k:v for k, v in graph.items() if len(v) == 3}
    centre = {k:v for k, v in graph.items() if len(v) == 4}

    n = int(math.sqrt(len(graph.keys())))

    grid = [[-1]*n for i in range(n)]

    coin_depart = list(coins.keys())[0]
    current = coin_depart
    placed = set([coin_depart]) | coins[coin_depart]
    voisins = list(coins[coin_depart])
    print(current, voisins, placed)
    currents = list((bords[voisins[0]] & bords[voisins[1]]).difference(placed))
    print(currents)
    current = currents[0]
    for i in range(n//2-1):
        print(current, voisins)
        voisins = list(centre[current].difference(placed))
        print("voisins", voisins)
        if len(voisins) != 2:
            raise ValueError("NON")
        currents = list((centre[voisins[0]] & centre[voisins[1]]).difference(placed))
        print("currents", currents)
        current = currents[0]
        placed.add(current)
        placed.add(voisins[0])
        placed.add(voisins[1])

    return current
        

        


    print(grid)

    return None

def part1_old(raw: str):
    """Résout la partie 1 et retourne le résultat."""
    lines = parse(raw)

    ids = set()
    for line in lines:
        nb, voisins = line.split("-")[0], line.split("-")[1].split(",")
        ids.add(nb)
        for voisin in voisins:
            ids.add(voisin)

    graph = {i: [] for i in ids}
    for line in lines:
        nb, voisins = line.split("-")[0], line.split("-")[1].split(",")
        for voisin in voisins:
            graph[nb].append(voisin)
            graph[voisin].append(nb)

    coins = {k:v for k, v in graph.items() if len(v) == 2}
    bords = {k:v for k, v in graph.items() if len(v) == 3}
    centre = {k:v for k, v in graph.items() if len(v) == 4}

    n = int(math.sqrt(len(graph.keys())))
    grid = [[-1]*n for i in range(n)]

    coin_depart = list(coins.keys())[0]
    grid[0][0] = coin_depart
    grid[0][1] = coins[coin_depart][0]
    placed = set([grid[0][0], grid[0][1]])
    for i in range(1,n-2):
        voisin = bords[grid[0][i]]
        voisin = [v for v in voisin if v in bords.keys() and v != grid[0][i-1]]

        grid[0][i+1] = voisin[0]

        placed.add(voisin[0])


    print(grid)

    return None

def part2(raw: str):
    """Résout la partie 1 et retourne le résultat."""
    lines = parse(raw)

    ids = set()
    for line in lines:
        nb, voisins = line.split("-")[0], line.split("-")[1].split(",")
        ids.add(nb)
        for voisin in voisins:
            ids.add(voisin)

    graph = {i: [] for i in ids}
    for line in lines:
        nb, voisins = line.split("-")[0], line.split("-")[1].split(",")
        for voisin in voisins:
            graph[nb].append(voisin)
            graph[voisin].append(nb)

    coins = {k:v for k, v in graph.items() if len(v) == 2}
    bords = {k:v for k, v in graph.items() if len(v) == 3}
    centre = {k:v for k, v in graph.items() if len(v) == 4}

    n = int(math.sqrt(len(graph.keys())))
    grid = [[-1]*n for i in range(n)]

    coin_depart = list(coins.keys())[0]
    grid[0][0] = coin_depart
    grid[0][1] = coins[coin_depart][0]
    placed = set([grid[0][0], grid[0][1]])
    for i in range(1,n-2):
        voisin = bords[grid[0][i]]
        voisin = [v for v in voisin if v in bords.keys() and v != grid[0][i-1]]

        grid[0][i+1] = voisin[0]

        placed.add(voisin[0])


    grid[0][n-1] = list(set(coins.keys()) & set(bords[grid[0][n-2]]))[0]

    for side in [0, n-1]:
        for j in range(1,n-1):
            voisin = graph[grid[j-1][side]]
            print("v1", voisin)
            # voisin = [v for v in voisin if v in bords.keys() and (j == 1 or v != grid[j-2][side]) and (j!=1 or v != grid[0][1] or v != grid[0][n-2])]
            voisin = set([v for v in voisin if v in bords.keys()]).difference(placed)

            print(voisin)
            if len(voisin) != 1:
                raise ValueError("Euh y'a plus que 1 voisin la")

            grid[j][side] = list(voisin)[0]

            placed.add(list(voisin)[0])


        grid[n-1][side] = list(set(coins.keys()) & set(bords[grid[n-2][side]]))[0]


    for i in range(1,n-1):
        voisin = graph[grid[n-1][i-1]]
        voisin = set([v for v in voisin if v in bords.keys()]).difference(placed)

        print(voisin)
        if len(voisin) != 1:
            raise ValueError("Euh y'a plus que 1 voisin la")

        grid[n-1][i] = list(voisin)[0]

        placed.add(list(voisin)[0])



    for i in range(1, n-1):
        for j in range(1, n-1):
            voisin = (set(graph[grid[i-1][j]]) & set(graph[grid[i][j-1]])).difference(placed)

            print(voisin)
            if len(voisin) != 1:
                raise ValueError("Euh y'a plus que 1 voisin la")

            grid[i][j] = list(voisin)[0]

            placed.add(list(voisin)[0])





    for i in range(n):
        for j in range(n):
            v = int(grid[i][j])
            if v <= 3 or v == 2026:
                print("\033[37;42m", end="")
            print(int(v), end = ", ")
            if v <= 3 or v == 2026:
                print("\033[0m", end="")

        print("")

    fake_coords = {}
    for i in range(n):
        for j in range(n):
            v = int(grid[i][j])
            if v <= 3 or v == 2026:
                fake_coords[v] = (i, j)

    distance_carre1 = (fake_coords[1][0] - fake_coords[2026][0])**2 + (fake_coords[1][1] - fake_coords[2026][1])**2 
    distance_carre2 = (fake_coords[2][0] - fake_coords[2026][0])**2 + (fake_coords[2][1] - fake_coords[2026][1])**2 
    distance_carre3 = (fake_coords[3][0] - fake_coords[2026][0])**2 + (fake_coords[3][1] - fake_coords[2026][1])**2 

    reel_cords1 = (47,30)
    reel_cords2 = (29,59)
    reel_cords3 = (56,35)

    import itertools
    for (x, y) in itertools.product(range(-100, 100), range(-100, 100)):

        distance_carre_reel1 = (reel_cords1[0] - x)**2 + (reel_cords1[1] - y)**2 
        distance_carre_reel2 = (reel_cords2[0] - x)**2 + (reel_cords2[1] - y)**2 
        distance_carre_reel3 = (reel_cords3[0] - x)**2 + (reel_cords3[1] - y)**2 

        if abs(distance_carre_reel1 - distance_carre1) < 0.1:
            if abs(distance_carre_reel2 - distance_carre2) < 0.1:
                if abs(distance_carre_reel3 - distance_carre3) < 0.1:
                    return (x,y)



    return None

def part2_old(raw: str):
    """Résout la partie 2 et retourne le résultat."""
    lines = parse(raw)

    ids = set()
    for line in lines:
        nb, voisins = line.split("-")[0], line.split("-")[1].split(",")
        ids.add(nb)
        for voisin in voisins:
            ids.add(voisin)

    graph = {i: set() for i in ids}
    for line in lines:
        nb, voisins = line.split("-")[0], line.split("-")[1].split(",")
        for voisin in voisins:
            graph[nb].add(voisin)
            graph[voisin].add(nb)

    n = int(math.sqrt(len(graph.keys())))

    placed = set([1])
    # grid = bidict({(47, 30): 1})
    to_place_strait = graph[1]
    to_place_diag = []



    return None


if __name__ == "__main__":
    import sys

    use_example = "--example" in sys.argv or "-e" in sys.argv
    filename = "example.txt" if use_example else "input.txt"
    input_path = DAY_DIR / filename

    if not input_path.exists():
        print(f"Fichier introuvable : {input_path}")
        sys.exit(1)

    data = input_path.read_text(encoding="utf-8")
    print(f"Partie 1 : {part1(data)}")
    print(f"Partie 2 : {part2(data)}")
