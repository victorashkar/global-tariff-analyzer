"""The dbt seed schedule_b_cn_lines: which of the EU's 8-digit CN lines each 8-digit Schedule B line's goods can fall in.

HS codes agree everywhere to six digits; the next two are national. The EU sets the CN's, the US Census Bureau sets
Schedule B's, each for its own needs, so equal digits are no sign of equal goods: CN 8518 30 10 is headphones used
with telephones, Schedule B 8518.30.10 telephone handsets; CN 0602 90 30 is vegetable and strawberry plants,
Schedule B 0602.90.30 chrysanthemums. A Schedule B line is matched to the CN lines by what the two texts say, read
here by hand, never by its digits alone.

Only the codes where the match can change a share are in the seed: the 6-digit codes some notice lists only in part
(PARTIAL), that is, where a notice prints some of the code's CN lines and leaves others out. Where a notice prints every
CN line of a code, every Schedule B line of it is listed whatever lines its goods fall in, and where a code has one CN
line, so is every Schedule B line of it. The CN lines of a code are those with EU imports from the US in Eurostat's
2025 data and those a notice prints (`cn_lines`); a CN line with no trade from the US and no print is not known here.

Each Schedule B line (`rows`) gets one of four rules:

  national digits agree    its goods are those of the CN line with the same eight digits, and of no other
  same goods, other digits its goods are those of one CN line with other digits (Schedule B 0713.33.30, navy beans
                           other than seed, is CN 0713 33 90, kidney beans other than for sowing)
  spans CN lines           Schedule B splits the code its own way and this line's goods can fall in several CN lines
  Schedule B does not      Schedule B has one 8-digit line for the code (such as 9001.10.00 for all of 9001.10) and the
  split the code           CN splits it: the line's goods can fall in every CN line of the code

The reason column says what the texts show. A US line whose goods can fall only in listed CN lines is listed, one
whose goods can fall only in unlisted lines is not, and one that spans both cannot be split by Schedule B: the mart
counts it whole, the 6-digit rule, and says how many dollars that is.

CN lines reserved for goods made in a named place (wine produced in the EU, Scotch whisky, Calvados) are left out of
the sets of the US lines of wine, whisky other than bourbon and other spirits: a good grown or made in the US cannot be
one. Census's exports count re-exports too (goods that entered the US and leave unchanged), and some of those can be:
of Schedule B 2208.30.90 to the EU in 2025, $50,979,550 of $409,057,385 were re-exports, which may hold Scotch. The
reason column of those lines says so.

`write` builds the seed from Census's CONCORD.TXT (Schedule B's 10-digit descriptions, sources/census_exports.py),
Eurostat's CN codelist CXT_NC (the English label of each CN line, sources/eurostat.py CODELIST) and the stored files; HAND holds the
judgments. tests/test_schedule_b.py checks the seed against the stored files.
"""
import csv
import re
from collections import defaultdict

FIELDS = ["hs6", "sb8", "cn8", "rule", "sb_description", "cn_description", "reason"]
RULES = ("national digits agree", "same goods, other digits", "spans CN lines", "Schedule B does not split the code")

US_MADE = ("a good made in the US cannot be one; Census's exports count re-exports too, of which some could be")


def _lines(code, *ends):
    return tuple(code + e for e in ends)


# Schedule B 8-digit line: (the CN lines its goods can fall in, why). Read from Schedule B's 10-digit descriptions
# (CONCORD.TXT of the December 2025 export file) and the CN's labels (Eurostat's CXT_NC), for the 33 codes some notice
# lists in part where both Schedule B and the CN split the code.
HAND = {
    # 0713.33 kidney beans: the CN splits for sowing / other, Schedule B by kind and for sowing / other.
    "07133310": (_lines("071333", "10"), "both lines are kidney beans, navy beans included, of a kind used for sowing"),
    "07133330": (_lines("071333", "90"), "navy or pea beans other than seed are kidney beans not for sowing"),
    "07133350": (_lines("071333", "90"), "kidney beans other than seed are kidney beans not for sowing"),
    # 1905.90 other bakers' wares.
    "19059010": (_lines("190590", "10", "30", "45", "70", "80"),
                 "Schedule B's bread, biscuits, pastries and cakes, frozen or not, take in the CN's matzos, bread, "
                 "biscuits and bakers' wares with and without 5% of sugar"),
    "19059090": (_lines("190590", "20", "55", "80"),
                 "Schedule B's line joins corn chips (CN 1905 90 55), pizza and quiche (1905 90 80) and communion "
                 "wafers and empty cachets (1905 90 20, not listed)"),
    # 2001.90 vegetables in vinegar.
    "20019034": (_lines("200190", "97"), "onions in vinegar are among the CN's other vegetables in vinegar"),
    "20019065": (_lines("200190", "10", "20", "30", "40", "50", "65", "70", "92", "97"),
                 "Schedule B's other vegetables, fruit and nuts in vinegar take in every CN line of the code, sweetcorn "
                 "(2001 90 30, not listed) among them"),
    # 2008.11 groundnuts.
    "20081110": (_lines("200811", "10"), "peanut butter on both sides"),
    "20081191": (_lines("200811", "91", "96", "98"),
                 "Schedule B's other prepared peanuts take in the CN's three lines of groundnuts other than peanut "
                 "butter, roasted or not, by size of packing"),
    # 2204.21 wine in containers of 2 litres or less.
    "22042120": (_lines("220421", "06", "07", "08", "09"),
                 "effervescent wine in 2-litre containers is the CN's wine in bottles with mushroom stoppers, with a "
                 "PDO (2204 21 06), a PGI (07, neither listed) or neither (08, 09)"),
    "22042140": (_lines("220421", "93", "94", "95", "96", "97", "98"),
                 "still wine of 14% vol or less: the CN's lines of wine not produced in the EU; its lines of wine "
                 "produced in the EU (2204 21 11 to 2204 21 91) are left out: " + US_MADE),
    "22042170": (_lines("220421", "93", "94", "95", "96", "97", "98"),
                 "still wine over 14% vol: the CN's lines of wine not produced in the EU, which do not split by "
                 "strength; those of wine produced in the EU are left out: " + US_MADE),
    # 2206.00 other fermented beverages.
    "22060015": (_lines("220600", "31", "51", "81"), "cider, still or sparkling, is the CN's three lines of cider and "
                                                     "perry"),
    "22060070": (_lines("220600", "10", "39", "59", "89"),
                 "Schedule B's mixtures and other fermented beverages take in the CN's mead and other fermented "
                 "beverages and piquette (2206 00 10, not listed)"),
    # 2208.30 whiskies.
    "22083060": (_lines("220830", "11", "19"), "bourbon on both sides, in any container"),
    "22083090": (_lines("220830", "82", "88"),
                 "whiskies other than bourbon: the CN's other whisky; its lines of Scotch whisky (2208 30 30 to "
                 "2208 30 79) are left out: " + US_MADE + " ($50,979,550 of the line's $409,057,385 to the EU in 2025 "
                 "were re-exports)"),
    # 2208.90 other spirits.
    "22089046": (_lines("220890", "33", "38", "69", "78"),
                 "kirschwasser is the CN's cherry spirit, ratafia one of its other spirituous beverages"),
    "22089051": (_lines("220890", "54", "75"), "tequila on both sides"),
    "22089090": (_lines("220890", "11", "19", "33", "38", "48", "56", "69", "71", "77", "78", "91", "99"),
                 "premixed cocktails and other spirituous beverages take in every CN line of the code but Calvados "
                 "(2208 90 45), which is left out: " + US_MADE),
    # 2707.99 products of coal tar.
    "27079910": (_lines("270799", "11", "19"), "light oil is the CN's two lines of crude light oils"),
    "27079920": (_lines("270799", "50"), "picolines are among the CN's pyridine and other basic products"),
    "27079940": (_lines("270799", "50", "99"), "carbazole can be one of the basic products or one of the other "
                                               "products of coal tar"),
    "27079955": (_lines("270799", "80"), "cresols of 75% purity or more are phenols with more than 50% of phenols"),
    "27079958": (_lines("270799", "80"), "other phenols are the CN's phenols with more than 50% of phenols"),
    "27079990": (_lines("270799", "91", "99"),
                 "Schedule B's line joins carbon black feedstock (CN 2707 99 91, for the manufacture of products of "
                 "heading 2803, not listed) and other oils of coal tar (2707 99 99)"),
    # 3206.49 other colouring matter.
    "32064920": (_lines("320649", "10", "70"), "preparations based on iron oxides can be fine-ground magnetite (not "
                                               "listed) or other colouring matter"),
    "32064955": (_lines("320649", "70"), "hexacyanoferrate pigments are among the CN's other colouring matter"),
    "32064960": (_lines("320649", "10", "70"), "Schedule B's cadmium and other colouring matter take in both CN "
                                               "lines, magnetite (not listed) among them"),
    # 3301.90 oleoresins and essential-oil by-products.
    "33019010": (_lines("330190", "21", "30"), "extracted oleoresins are the CN's oleoresins of liquorice and hops "
                                               "and of other plants (not listed)"),
    "33019050": (_lines("330190", "10", "90"), "concentrates in fats and terpenic by-products are the CN's lines of "
                                               "terpenic by-products and of concentrates, neither listed"),
    # 3402.39 other anionic surface-active agents.
    "34023910": (_lines("340239", "10", "90"),
                 "aromatic anionic agents take in the aqueous solution of disodium alkyl oxydi(benzenesulphonate) "
                 "(CN 3402 39 10, not listed) and others"),
    "34023990": (_lines("340239", "90"), "anionic agents that are not aromatic can only be the CN's other anionic "
                                         "agents"),
    # 3824.99 other chemical products.
    "38249911": (_lines("382499", "75", "96"), "cultured crystals in ingots are among the CN's undoped lithium "
                                               "niobate and other inorganic preparations"),
    "38249919": (_lines("382499", "75", "96"), "cultured crystals other than ingots, as 3824.99.11"),
    "38249941": (_lines("382499", "55", "92", "93"), "fatty substances are glycerol esters or other organic "
                                                     "preparations"),
    "38249950": (_lines("382499", "92", "93"), "chlorinated hydrocarbon mixtures are organic preparations, liquid "
                                               "or not"),
    "38249955": (_lines("382499", "92", "93"), "halogenated hydrocarbon mixtures are organic preparations"),
    "38249975": (_lines("382499", "30"), "naphthenic acids and their salts and esters on both sides"),
    "38249993": (_lines("382499", "10", "15", "20", "25", "30", "45", "50", "55", "61", "62", "64", "65", "70", "75",
                        "80", "85", "86", "92", "93", "96"),
                 "Schedule B's line joins mixtures of alcohols, of phosphorus compounds and the chemical products not "
                 "elsewhere specified: every CN line of the code, the pharmaceutical intermediates and preparations "
                 "(3824 99 62 and 64, not listed) among them"),
    # 3901.90 other polymers of ethylene.
    "39019010": (_lines("390190", "30", "80"), "elastomeric ethylene polymers can be the CN's A-B-A block "
                                               "copolymers (3901 90 30, not listed) or other polymers"),
    "39019055": (_lines("390190", "30", "80"), "ethylene copolymers take in the ionomer resin (not listed) and "
                                               "others"),
    "39019090": (_lines("390190", "30", "80"), "other polymers of ethylene can fall in both CN lines"),
    # 3905.99 other vinyl polymers.
    "39059930": (_lines("390599", "90"), "polyvinyl carbazole is among the CN's other vinyl polymers"),
    "39059980": (_lines("390599", "10", "90"), "other vinyl polymers take in poly(vinyl formal) (listed) and others"),
    # 3906.90 other acrylic polymers: the CN names single polymers, Schedule B splits elastomeric / other.
    "39069010": (_lines("390690", "10", "20", "30", "40", "50", "60", "90"),
                 "Schedule B splits by elastomeric or not, the CN by named polymer: either can fall in every CN line"),
    "39069060": (_lines("390690", "10", "20", "30", "40", "50", "60", "90"),
                 "Schedule B splits by elastomeric or not, the CN by named polymer: either can fall in every CN line"),
    # 3911.90 other polymers.
    "39119010": (_lines("391190", "19", "92", "99"), "elastomeric resins are neither polysulphone nor polyphenylene "
                                                     "sulphide, so the CN's other polymers"),
    "39119061": (_lines("391190", "11", "13", "19", "92", "99"),
                 "polysulfides and polysulfones take in the CN's polysulphone and polyphenylene sulphide (3911 90 11 "
                 "and 13, not listed) and others"),
    # 4002.19 styrene-butadiene rubber.
    "40021914": (_lines("400219", "20"), "SBS block copolymers in granules, crumbs or powders on both sides"),
    "40021916": (_lines("400219", "30"), "S-SBR in bales on both sides"),
    "40021990": (_lines("400219", "10", "90"), "Schedule B's other SBR and XSBR take in E-SBR in bales (listed) and "
                                               "other SBR (not listed)"),
    # 4202.92 cases and bags of plastic sheeting or textiles: Schedule B joins the two materials, the CN does not.
    "42029205": (_lines("420292", "19", "98"), "insulated food bags of plastic (listed) or of textile (not listed)"),
    "42029250": (_lines("420292", "15", "98"), "musical instrument cases of plastic (listed) or of textile (not "
                                               "listed)"),
    "42029270": (_lines("420292", "11", "19", "91", "98"), "other containers of plastic or textile take in all four "
                                                           "CN lines"),
    # 4409.29 non-coniferous wood shaped along its edges.
    "44092911": (_lines("440929", "99"), "siding is among the CN's other shaped wood"),
    "44092926": (_lines("440929", "91"), "flooring strips and friezes for parquet on both sides"),
    "44092946": (_lines("440929", "10"), "mouldings on both sides"),
    "44092971": (_lines("440929", "99"), "dowel rods are among the CN's other shaped wood"),
    "44092996": (_lines("440929", "99"), "other shaped wood on both sides"),
    # 4411.94 fibreboard of 0.5 g/cm3 or less.
    "44119410": (_lines("441194", "10"), "neither mechanically worked nor surface covered, on both sides"),
    "44119480": (_lines("441194", "90"), "mechanically worked or surface covered, on both sides"),
    # 4412.33 plywood with an outer ply of other non-coniferous wood.
    "44123306": (_lines("441233", "10"), "an outer ply of birch on both sides"),
    "44123326": (_lines("441233", "90"), "walnut is one of the species the CN's 4412 33 90 names"),
    "44123332": (_lines("441233", "20", "30", "90"),
                 "other non-coniferous outer plies can be poplar (listed), eucalyptus (not listed) or the named "
                 "species"),
    "44123357": (_lines("441233", "20", "30", "90"), "as 4412.33.32, other plywood of the subheading"),
    # 7010.90 glass containers.
    "70109005": (_lines("701090", "21", "71", "79"),
                 "pharmaceutical containers are the CN's containers for pharmaceutical products (not listed) or, "
                 "made from tubing, its phials (listed)"),
    "70109020": (_lines("701090", "21", "31", "91", "99"), "containers for perfume or toilet preparations are among "
                                                           "the CN's containers for other goods"),
    "70109030": (_lines("701090", "21", "31", "91", "99"), "as 7010.90.20, made otherwise than by machine"),
    "70109050": (_lines("701090", "10", "21", "31", "41", "43", "45", "47", "51", "53", "55", "57", "61", "67", "91",
                        "99"),
                 "other glass containers take in every CN line of the code but those for pharmaceutical products"),
    # 7307.22 stainless threaded fittings.
    "73072210": (_lines("730722", "10"), "sleeves on both sides"),
    "73072250": (_lines("730722", "90"), "elbows and bends on both sides"),
    # 7318.15 screws and bolts.
    "73181520": (_lines("731815", "20", "35", "42", "48", "52", "58", "62", "68", "75", "82", "88", "95"),
                 "Schedule B's bolts are not split by head, steel or strength: every CN line, the stainless hexagon "
                 "bolts (7318 15 75, not listed) among them"),
    "73181550": (_lines("731815", "35", "42", "48"), "threaded studs are screws and bolts without heads"),
    "73181590": (_lines("731815", "20", "35", "42", "48", "52", "58", "62", "68", "75", "82", "88", "95"),
                 "other threaded fasteners can fall in every CN line"),
    # 7326.90 other articles of iron or steel: the CN splits by kind of article and by forging, Schedule B otherwise.
    "73269010": (_lines("732690", "30", "40", "50", "60", "92", "94", "96", "98"),
                 "articles of tinplate can be any of the CN's articles"),
    "73269035": (_lines("732690", "92", "94", "96", "98"), "pocket containers can be forged, sintered or other "
                                                           "articles"),
    "73269060": (_lines("732690", "30", "40", "50", "60", "92", "94", "96", "98"),
                 "articles plated with precious metal can be any of the CN's articles"),
    "73269086": (_lines("732690", "30", "40", "50", "60", "92", "94", "96", "98"),
                 "Schedule B's line joins grounding rods, pipe hangers, ladders and other articles: every CN line"),
    # 7604.29 bars, rods and profiles of aluminium alloys.
    "76042910": (_lines("760429", "90"), "profiles other than hollow are the CN's solid profiles"),
    "76042930": (_lines("760429", "10"), "bars and rods of round cross-section are the CN's bars and rods"),
    "76042950": (_lines("760429", "10"), "bars and rods of other cross-sections are the CN's bars and rods"),
    # 7606.12 plates and sheets of aluminium alloys.
    "76061230": (_lines("760612", "11", "19", "30", "50", "92", "93", "99"),
                 "Schedule B's not-clad plates of any thickness over 0.2 mm take in every CN line; the CN splits at 3 "
                 "and 6 mm, Schedule B's 10-digit lines at 6.3 mm"),
    "76061260": (_lines("760612", "11", "19", "30", "50", "92", "93", "99"),
                 "clad plates can be of any thickness and use the CN names"),
    # 8503.00 parts of motors and generators.
    "85030020": (_lines("850300", "98"), "commutators are among the CN's other parts not cast"),
    "85030050": (_lines("850300", "10", "20", "91", "98"), "other motor parts take in all four CN lines"),
    "85030060": (_lines("850300", "10", "20", "91", "98"), "generator and other parts take in all four CN lines"),
    # 8529.10 aerials.
    "85291020": (_lines("852910", "11", "30", "65", "69", "80", "95"),
                 "television antennas and their parts span the CN's aerials, filters and parts"),
    "85291040": (_lines("852910", "11", "69", "80", "95"),
                 "radar and navigation antennas and parts are the CN's other aerials (not listed), filters or parts "
                 "(not listed)"),
    "85291090": (_lines("852910", "11", "30", "65", "69", "80", "95"), "other aerials and parts can fall in every "
                                                                       "CN line"),
    # 8537.10 control boards for 1,000 V or less.
    "85371060": (_lines("853710", "98"), "motor control centres are among the CN's other boards and cabinets"),
    "85371090": (_lines("853710", "10", "91", "95", "98"),
                 "Schedule B's line joins switchgear, numerical controls, panel boards and programmable controllers: "
                 "every CN line, the touch screens (8537 10 95) the only one listed"),
    # 9014.20 aeronautical navigation instruments.
    "90142020": (_lines("901420", "80"), "optical instruments are not inertial navigation systems, so the CN's other "
                                         "instruments"),
    "90142040": (_lines("901420", "20", "80"), "automatic pilots can hold an inertial system or not"),
    "90142060": (_lines("901420", "20", "80"), "electrical instruments take in inertial navigation systems (not "
                                               "listed) and others"),
    "90142080": (_lines("901420", "20", "80"), "civil-aircraft and other instruments take in both CN lines"),
    # 9018.90 other medical instruments.
    "90189015": (_lines("901890", "20", "84"), "optical instruments take in endoscopes (not listed) and others"),
    "90189030": (_lines("901890", "60"), "anaesthetic instruments on both sides"),
    "90189040": (_lines("901890", "84"), "percussion hammers and stethoscopes are among the CN's other instruments"),
    "90189050": (_lines("901890", "10"), "instruments for measuring blood pressure on both sides"),
    "90189060": (_lines("901890", "40", "84"), "electro-surgical instruments take in diathermic apparatus (not "
                                               "listed) and others"),
    "90189070": (_lines("901890", "30", "40", "50", "75", "84"),
                 "Schedule B's line joins dialysis, ultrasonic and other therapeutic and electro-medical apparatus: "
                 "dialysis equipment, diathermic, infusion and nerve-stimulation apparatus (none listed) and others"),
    "90189080": (_lines("901890", "10", "20", "30", "40", "50", "60", "75", "84"),
                 "other instruments can fall in every CN line"),
}


def label(text):
    """The CN label of the current nomenclature: Eurostat's CXT_NC joins a code's labels of earlier years after its
    first period marker, such as '(2017-2500)'."""
    return re.split(r"\(\d{4}-\d{4}\)", text or "")[0].strip()


def cn_lines(eurostat_rows, notice_lines):
    """{6-digit code: set of CN lines}: those with EU imports from the US (Eurostat) and those a notice prints."""
    out = defaultdict(set)
    for r in eurostat_rows:
        out[r["hs6"]].add(r["cn8"])
    for r in notice_lines:
        out[r["hs6"]].add(r["code"])
    return out


def partial(notice_lines, lines):
    """The 6-digit codes some notice lists only in part: it prints some CN line of the code and leaves another out."""
    printed = defaultdict(set)
    for r in notice_lines:
        printed[(r["symbol"], r["hs6"])].add(r["code"])
    return sorted({hs6 for (_, hs6), codes in printed.items() if lines[hs6] - codes})


def rule_of(sb8, cns, splits):
    if not splits:
        return RULES[3]
    if len(cns) == 1:
        return RULES[0] if cns[0] == sb8 else RULES[1]
    return RULES[2]


def rows(concordance, eurostat_rows, notice_lines, cn_labels):
    """The seed's rows, one per Schedule B line of a PARTIAL code and CN line its goods can fall in, sorted. A
    Schedule B line of a code Schedule B splits must be in HAND; one of a code it does not split falls in every CN
    line of the code. ValueError for a Schedule B line of a split code missing from HAND or a CN line HAND names that
    is not a CN line of the code."""
    lines = cn_lines(eurostat_rows, notice_lines)
    sb = defaultdict(lambda: defaultdict(list))
    for number, text in concordance.items():
        sb[number[:6]][number[:8]].append(text)
    out = []
    for hs6 in partial(notice_lines, lines):
        own = sb[hs6]
        splits = len(own) > 1
        for sb8 in sorted(own):
            if splits:
                if sb8 not in HAND:
                    raise ValueError("Schedule B %s splits %s and is not matched by hand" % (sb8, hs6))
                cns, reason = HAND[sb8]
                unknown = set(cns) - lines[hs6]
                if unknown:
                    raise ValueError("%s names %s, not a CN line of %s" % (sb8, sorted(unknown), hs6))
            else:
                cns = tuple(sorted(lines[hs6]))
                reason = ("Schedule B has one 8-digit line for %s.%s, the CN %d: a Schedule B number cannot show "
                          "which CN line a good falls in" % (hs6[:4], hs6[4:], len(cns)))
            described = " | ".join(sorted(set(own[sb8])))
            for cn8 in cns:
                out.append({"hs6": hs6, "sb8": sb8, "cn8": cn8, "rule": rule_of(sb8, cns, splits),
                            "sb_description": described, "cn_description": label(cn_labels.get(cn8)),
                            "reason": reason})
    return out


def write(path, seed_rows):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(seed_rows)
