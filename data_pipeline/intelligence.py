"""Denominator compatibility gates: never compute rates from mismatched units."""
import math


def population_rate(crashes, population, *, count_year, population_year, count_geography, population_geography, nonoverlapping):
    if count_year != population_year or count_geography != population_geography or not nonoverlapping:
        raise ValueError('Population rates require the same year, matching boundaries and nonoverlapping units')
    if isinstance(crashes, bool) or isinstance(population, bool) or not math.isfinite(crashes) or not math.isfinite(population):
        raise ValueError('Finite counts and population required')
    if crashes < 0 or int(crashes) != crashes or population <= 0 or int(population) != population:
        raise ValueError('Whole nonnegative crashes and positive population required')
    return crashes / population * 100000
