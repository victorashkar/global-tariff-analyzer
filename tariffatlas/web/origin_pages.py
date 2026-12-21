"""Page and export that test a good's origin under a trade agreement: its regional value content by each
method, the product-specific rule of its code under USMCA, KORUS or CAFTA-DR (change of tariff classification, de
minimis, and value content where the rule asks for it), and for a passenger vehicle or light truck the four tests of
the USMCA Appendix to Annex 4-B (customs/automotive.py)."""
from dataclasses import replace
from datetime import date

from flask import Blueprint, Response, render_template, request

from .. import charts
from ..customs import (automotive, korus_textiles, origin_deck, origin_workbook, supplier_costs, tariff_shift,
                       yarn_suppliers)
from ..customs.workbook import MIMETYPE
from ..customs.regional_value import AGREEMENTS, METHODS, ContentError, Costs, qualify
from ..sources import usmca
from .csvfile import csv_response
from .inputs import read_number

MAX_AMOUNT = 1e12
EXAMPLE = {"agreement": "KORUS", "value": "10000", "non_originating": "4000", "originating": "3000",
           "total_cost": "9000", "excluded_costs": "1000"}
FIGURES = {"value": "Value of the good (adjusted or transaction value)",
           "non_originating": "Non-originating materials (VNM), unknown origin included, before accumulation",
           "originating": "Originating materials (VOM)", "total_cost": "Producer's total cost, for net cost",
           "excluded_costs": "Of which promotion, royalties, shipping, non-allowable interest"}
# An invented good, worked by hand in docs/HOW_IT_WORKS.md: a boiler part of 8402.90 made in Mexico.
SHIFT_EXAMPLE = {"agreement": "USMCA", "hts": "8402.90", "value": "10000", "total_cost": "9000", "excluded_costs": "1000",
                 "materials": "7308.90, 3000, steel structure\n8402.90, 900, boiler part"}
# An invented boiler part of 8402.90 made in Mexico with a shell machined by a Mexican supplier, worked by hand in
# docs/HOW_IT_WORKS.md (USMCA Article 4.11.3). The shell, $4,500, stays in heading 84.02, so it fails way 1 (a change
# of heading) and is more than de minimis forgives ($1,000). Way 2 asks 60% by transaction value or 50% by net cost.
# Without the supplier's figures VNM is 2,000 + 4,500 = 6,500: (10,000 - 6,500) / 10,000 = 35.00% and
# (8,000 - 6,500) / 8,000 = 18.75%, so the good fails. The supplier used $1,500 of imported steel in the shell, so the
# $3,000 of work done in Mexico leaves VNM: 2,000 + 1,500 = 3,500, 65.00% and 56.25%, and the good meets way 2.
SUPPLIER_EXAMPLE = {"agreement": "USMCA", "hts": "8402.90", "value": "10000", "total_cost": "9000",
                    "excluded_costs": "1000",
                    "materials": "7308.90, 2000, steel frame from China\n"
                                 "8402.90, 4500, machined boiler shell, supplier Mexico 1500"}
# The same shell machined by a supplier in China: Article 4.11.3 does not reach it, and nothing changes.
SUPPLIER_OUTSIDE_EXAMPLE = dict(SUPPLIER_EXAMPLE, materials=SUPPLIER_EXAMPLE["materials"].replace(
    "supplier Mexico", "supplier China"))
SUPPLIER_EXAMPLES = (SUPPLIER_EXAMPLE, SUPPLIER_OUTSIDE_EXAMPLE)
# An invented good under a Party-specific tariff item, worked by hand in docs/HOW_IT_WORKS.md: an electric rider-type
# fork-lift truck of US line 8427.10.40 (tariff item 8427.10.aa) made in Mexico, with a mast made in the United States.
ITEM_EXAMPLE = {"agreement": "USMCA", "hts": "8427.10.40", "value": "30000", "total_cost": "27000",
                "excluded_costs": "1500",
                "materials": "8501.52.80, 2400, traction motor\n8431.20.00, 3000, mast assembly, US\n"
                             "8507.60.00, 6000, lithium-ion battery\n7325.99.10, 1200, cast iron counterweight\n"
                             "4012.90.10, 600, solid tyres"}
# An invented good on a line Section C does not print, worked by hand in docs/HOW_IT_WORKS.md: a chocolate milk drink
# of 2202.99.10, which was 2202.90.10 (tariff item 2202.90.cc) until HS 2017, made in Mexico from imported milk powder.
RENUMBERED_EXAMPLE = {"agreement": "USMCA", "hts": "2202.99.10", "value": "10000", "total_cost": "9000",
                      "excluded_costs": "500",
                      "materials": "0402.10.00, 3000, skimmed milk powder\n1805.00.00, 500, cocoa powder\n"
                                   "1701.99.10, 400, sugar"}
# An invented knitted cotton shirt of 6105.10 made in Mexico, worked by hand in docs/HOW_IT_WORKS.md: its knitted body,
# the component that determines its classification, weighs 200 g, 16 g of it non-originating nylon filament yarn of
# chapter 54, which the rule of 61.05 excepts: 8% of the component's weight, within the 10% of Article 6.1.3.
TEXTILE_EXAMPLE = {"agreement": "USMCA", "hts": "6105.10.00", "value": "12", "total_cost": "10", "excluded_costs": "0.5",
                   "weight": "0.2",
                   "materials": "5402.45.00, 0.40, nylon filament yarn, 0.016 kg\n9606.21.40, 0.30, plastic buttons"}
# An invented passenger vehicle of 8703.23.01 made in Mexico, worked by hand in docs/HOW_IT_WORKS.md: regional value
# content (30,000 - 2,000 - 7,000) / 28,000 = 75% exactly; four core parts, the gear box below 75% alone but the
# super-core at 78%; 72% originating steel and 75% aluminum; labor value content 27 + 9 + 5 = 41.
AUTO_EXAMPLE = {"agreement": "USMCA", "hts": "8703.23.01", "value": "32000", "non_originating": "7000",
                "total_cost": "30000", "excluded_costs": "2000", "auto_vehicle": "passenger vehicle",
                "auto_parts": "8407.34, 4000, 800, engine\n8708.40, 2500, 700, gear box\n8708.80, 1500, 300, suspension\n"
                              "8708.29, 2000, 400, body stampings",
                "auto_steel_total": "50000000", "auto_steel_originating": "36000000",
                "auto_aluminum_total": "10000000", "auto_aluminum_originating": "7500000",
                "auto_purchases": "5600, 24.50, engine plant, Ohio\n1400, 19.00, transmission plant, Ontario\n"
                                  "3000, 8.20, seats and wiring, Mexico\n560, 16.00, assembly labour (elected)",
                "auto_technology_wages": "135000000", "auto_production_wages": "1500000000", "auto_assembly": "1"}
# The same car buying 65% originating steel; with R&D and IT wages of 6% of production wages (labor value content
# 27 + 6 + 5 = 38); and as a light truck of 8704.21.01 whose engine plant sells it 6,440 (30 + 9 + 5 = 44, short of 45).
AUTO_STEEL_EXAMPLE = dict(AUTO_EXAMPLE, auto_steel_originating="32500000")
AUTO_LVC_EXAMPLE = dict(AUTO_EXAMPLE, auto_technology_wages="90000000")
TRUCK_EXAMPLE = dict(AUTO_EXAMPLE, hts="8704.21.01", auto_vehicle="light truck",
                     auto_purchases=AUTO_EXAMPLE["auto_purchases"].replace("5600, 24.50", "6440, 24.50"))
AUTO_EXAMPLES = (AUTO_EXAMPLE, AUTO_STEEL_EXAMPLE, AUTO_LVC_EXAMPLE, TRUCK_EXAMPLE)
# An invented electric range of 8516.60.40 made in Korea, worked by hand in docs/HOW_IT_WORKS.md: its heating elements
# of 8516.80 stay in heading 85.16, so they miss the change of heading KORUS Annex 6-A asks, but at $450 of an
# adjusted value of $10,000 (4.5%) Article 6.6.1 forgives them. At $1,200 (12%) it would not.
KOREA_EXAMPLE = {"agreement": "KORUS", "hts": "8516.60.40", "value": "10000", "originating": "2500",
                 "materials": "7326.90.86, 1800, stainless steel housing\n8537.10.91, 1200, control board\n"
                              "8516.80.80, 450, heating elements"}
# An invented cotton T-shirt of 6109.10.00 sewn in Guatemala from jersey knit in China, worked by hand in
# docs/HOW_IT_WORKS.md: CAFTA-DR's rule of 61.09 excepts fabric of 60.01 to 60.06 (yarn forward), and the fabric is 0.19
# kg of the 0.2 kg body, 95%, far over the 10% of Article 3.25.7.
GUATEMALA_EXAMPLE = {"agreement": "CAFTA-DR", "hts": "6109.10.00", "value": "6", "originating": "1.2", "weight": "0.2",
                     "materials": "6006.22.90, 2.10, cotton jersey knit fabric, 0.19 kg\n5807.10.20, 0.05, woven label, "
                                  "0.002 kg"}
# Three invented cotton T-shirts of 6109.10.00 from a Korean mill that spins, knits and sews, worked by hand in
# docs/HOW_IT_WORKS.md. The body, the component that determines the classification, weighs 0.2 kg. KORUS Annex 4-A's
# rule of 61.09 is yarn forward: raw cotton from India changes chapter and is not excepted, so the first shirt meets
# it; the second is knit from cotton yarn bought in China (5205.12, excepted), 0.19 kg of 0.2 kg, 95%, far over the 7%
# of Article 4.2.7; the third has stripes of Chinese nylon filament yarn (5402.45, 0.008 kg, 4.00%) and viscose yarn
# (5510.11, 0.005 kg, 2.50%), both excepted, together 6.50% of the body, within 7%, so de minimis saves it.
KOREA_SHIRT_EXAMPLE = {"agreement": "KORUS", "hts": "6109.10.00", "value": "8", "originating": "1.2", "weight": "0.2",
                       "assembled": "1", "materials": "5201.00.18, 0.70, raw cotton from India"}
KOREA_SHIRT_FAILS_EXAMPLE = dict(KOREA_SHIRT_EXAMPLE,
                                 materials="5205.12.10, 1.90, cotton yarn from China, 0.19 kg")
KOREA_SHIRT_DE_MINIMIS_EXAMPLE = dict(KOREA_SHIRT_EXAMPLE, materials=(
    "5201.00.18, 0.70, raw cotton from India\n5402.45.90, 0.12, nylon filament yarn from China, 0.008 kg\n"
    "5510.11.00, 0.06, viscose yarn from China, 0.005 kg"))
KOREA_SHIRT_EXAMPLES = (KOREA_SHIRT_EXAMPLE, KOREA_SHIRT_FAILS_EXAMPLE, KOREA_SHIRT_DE_MINIMIS_EXAMPLE)
# The second shirt again, its Chinese cotton yarn marked short supply (KORUS Section XI, Rule 2(b): a fabric formed in
# the Parties from a yarn on the list in Appendix 4-B-1), entered on 1 December 2026: once with the box ticked that the
# yarn matches an entry, once without. Both fail, worked by hand in docs/HOW_IT_WORKS.md: the list of the United States
# prints "No items.", and Annex 4-B ceased to apply on January 1, 2017; without the tick the claim is not even made.
KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE = dict(KOREA_SHIRT_EXAMPLE, short_supply="1", entry_date="2026-12-01",
                                        materials="5205.12.10, 1.90, cotton yarn from China, 0.19 kg, short supply")
KOREA_SHIRT_UNTICKED_EXAMPLE = dict(KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE, short_supply="")
# An invented gift box from Korea put up for retail sale, classified by its scarf under General Rule of Interpretation 3
# (6117.10.60): a knitted cotton scarf that originates and knitted cotton gloves of 6116.92.64 that do not. With the
# gloves at $1.80 of a customs value of $20, 9.00%, Article 4.2.8 lets the set originate; at $2.20, 11.00%, it does not.
KOREA_SET_EXAMPLE = {"agreement": "KORUS", "hts": "6117.10.60", "value": "20",
                     "set_value": "20", "set_goods": "6117.10.60, 18.20, knitted cotton scarf, originating\n"
                                                    "6116.92.64, 1.80, knitted cotton gloves, non-originating"}
KOREA_SET_OVER_EXAMPLE = dict(KOREA_SET_EXAMPLE, set_goods=(
    "6117.10.60, 17.80, knitted cotton scarf, originating\n6116.92.64, 2.20, knitted cotton gloves, non-originating"))
KOREA_SET_EXAMPLES = (KOREA_SET_EXAMPLE, KOREA_SET_OVER_EXAMPLE)
# The same gift box with each good traced through its own rule (KORUS Annex 4-A, 61.13 through 61.17, yarn forward),
# worked by hand in docs/HOW_IT_WORKS.md: the scarf (component 0.1 kg) is knit in Korea from yarn spun there from raw
# cotton from India, which changes chapter and is not excepted, so it originates; the gloves (0.05 kg) are knit from
# cotton yarn bought in China (5205.12, excepted), 0.045 kg, 90.00% of their weight, far over the 7% of Article
# 4.2.7, so they do not. Nobody types either origin: at $1.80 of $20 (9.00%) the set originates, at $2.20 (11.00%) not.
KOREA_TRACED_SET_EXAMPLE = {"agreement": "KORUS", "hts": "6117.10.60", "value": "20", "set_value": "20", "assembled": "1",
                            "set_goods": "6117.10.60, 18.20, knitted cotton scarf, 0.1 kg\n"
                                         "- 5201.00.18, 1.10, raw cotton from India\n"
                                         "6116.92.64, 1.80, knitted cotton gloves, 0.05 kg\n"
                                         "- 5205.12.10, 0.60, cotton yarn from China, 0.045 kg"}
KOREA_TRACED_SET_OVER_EXAMPLE = dict(KOREA_TRACED_SET_EXAMPLE, set_goods=KOREA_TRACED_SET_EXAMPLE["set_goods"].replace(
    "18.20", "17.80").replace("1.80", "2.20"))
# An invented gift box from Honduras under CAFTA-DR (Article 3.25.9), worked by hand in docs/HOW_IT_WORKS.md: the same
# scarf and gloves, the gloves typed "originating" by mistake. Annex 4.1's rule of 61.13 through 61.17 excepts the
# yarns of 52.04 through 52.12 too, and 0.045 kg of Chinese yarn is 90.00% of the gloves' 0.05 kg, over the 10% of
# Article 3.25.7, so the gloves do not originate whatever was typed: $1.40 of $10 is 14.00%, so the set does not.
HONDURAS_SET_EXAMPLE = {"agreement": "CAFTA-DR", "hts": "6117.10.60", "value": "10", "assembled": "1",
                        "set_goods": "6117.10.60, 8.60, knitted cotton scarf, 0.1 kg\n"
                                     "- 5201.00.18, 0.55, raw cotton from India\n"
                                     "6116.92.64, 1.40, knitted cotton gloves, 0.05 kg, originating\n"
                                     "- 5205.12.10, 0.45, cotton yarn from China, 0.045 kg"}
TRACED_SET_EXAMPLES = (KOREA_TRACED_SET_EXAMPLE, KOREA_TRACED_SET_OVER_EXAMPLE, HONDURAS_SET_EXAMPLE)
# Invented T-shirts of 6109.10.00 knit and sewn from cotton yarn bought from a spinner, each yarn traced to its
# supplier's cotton, worked by hand in docs/HOW_IT_WORKS.md. KORUS Annex 4-A's rule of 52.01 through 52.07 asks a change
# from any other chapter: raw cotton of 52.01 is in the yarn's own chapter, so a yarn spun in Korea from Indian cotton
# is not originating (0.19 kg of 0.19 kg, 100%, over the 7% of Article 4.2.7), while one spun there from US cotton is.
# The shirt of the first passes the rule of 61.09; the shirt of the second fails it (0.19 kg of the 0.2 kg body, 95%).
KOREA_YARN_EXAMPLE = {"agreement": "KORUS", "hts": "6109.10.00", "value": "8", "originating": "1.2", "weight": "0.2",
                      "assembled": "1", "materials": "5205.12.10, 1.90, cotton yarn from a Korean spinner, 0.19 kg",
                      "suppliers": "5205.12.10, Korea, cotton yarn from a Korean spinner, 0.19 kg\n"
                                   "- 5201.00.18, United States, raw cotton, 0.19 kg"}
KOREA_YARN_INDIA_EXAMPLE = dict(KOREA_YARN_EXAMPLE, suppliers=KOREA_YARN_EXAMPLE["suppliers"].replace(
    "United States", "India"))
# The body knit from that originating yarn (0.184 kg) with stripes of a combed cotton yarn of 5205.22 spun in Korea from
# Indian cotton (0.016 kg): the stripe yarn is not originating, and 0.016 / 0.2 = 8.00% of the body is over KORUS's 7%,
# so the shirt fails. The same shirt sewn in Honduras under CAFTA-DR, the body yarn spun in Honduras from US cotton and
# the stripe yarn in Guatemala from Indian cotton: 8.00% is within the 10% of Article 3.25.7, so it meets the rule.
KOREA_STRIPES_EXAMPLE = dict(KOREA_YARN_EXAMPLE, materials=(
    "5205.12.10, 1.75, cotton yarn for the body, 0.184 kg\n5205.22.00, 0.15, combed cotton yarn for the stripes, "
    "0.016 kg"), suppliers=(
    "5205.12.10, Korea, cotton yarn for the body, 0.184 kg\n- 5201.00.18, United States, raw cotton, 0.184 kg\n"
    "5205.22.00, Korea, combed cotton yarn for the stripes, 0.016 kg\n- 5201.00.18, India, raw cotton, 0.016 kg"))
HONDURAS_STRIPES_EXAMPLE = dict(KOREA_STRIPES_EXAMPLE, agreement="CAFTA-DR", suppliers=(
    "5205.12.10, Honduras, cotton yarn for the body, 0.184 kg\n- 5201.00.18, United States, raw cotton, 0.184 kg\n"
    "5205.22.00, Guatemala, combed cotton yarn for the stripes, 0.016 kg\n- 5201.00.18, India, raw cotton, 0.016 kg"))
YARN_EXAMPLES = (KOREA_YARN_EXAMPLE, KOREA_YARN_INDIA_EXAMPLE, KOREA_STRIPES_EXAMPLE, HONDURAS_STRIPES_EXAMPLE)
# An invented men's woven cotton shirt of 6205.20.20 cut and sewn in Korea from bleached cotton shirting (5208.21.40,
# 0.25 kg of the body) bought from a Korean mill that wove it from combed cotton yarn (5205.26.00) spun in Korea, worked
# by hand in docs/HOW_IT_WORKS.md. KORUS Annex 4-A's rule of 6205.20 through 6205.30 excepts the fabrics of 52.08
# through 52.12; the rule of the fabric, 52.08 through 52.12, excepts the yarns of 52.05 through 52.06; the rule of the
# yarn, 52.01 through 52.07, wants the change from any other chapter, which raw cotton of 52.01 does not make. Spun from
# US cotton, the yarn is originating, so the fabric is, so the shirt meets its rule; spun from Indian cotton, the yarn
# fails (0.25 kg of 0.25 kg, 100%, over the 7% of Article 4.2.7), so the fabric fails (100%), so the shirt fails (0.25
# kg of the 0.25 kg body, 100%).
KOREA_FABRIC_EXAMPLE = {"agreement": "KORUS", "hts": "6205.20.20", "value": "15", "originating": "2.5", "weight": "0.25",
                        "assembled": "1",
                        "materials": "5208.21.40, 4.50, bleached cotton shirting from a Korean mill, 0.25 kg",
                        "suppliers": "5208.21.40, Korea, bleached cotton shirting from a Korean mill, 0.25 kg\n"
                                     "- 5205.26.00, Korea, combed cotton yarn, 0.25 kg\n"
                                     "-- 5201.00.18, United States, raw cotton, 0.25 kg"}
KOREA_FABRIC_INDIA_EXAMPLE = dict(KOREA_FABRIC_EXAMPLE, suppliers=KOREA_FABRIC_EXAMPLE["suppliers"].replace(
    "United States", "India"))
FABRIC_EXAMPLES = (KOREA_FABRIC_EXAMPLE, KOREA_FABRIC_INDIA_EXAMPLE)
# An invented gift box from Guatemala under CAFTA-DR (Article 3.25.9), worked by hand in docs/HOW_IT_WORKS.md: a
# knitted cotton scarf traced as in the Honduran box, and knitted cotton gloves of 6116.92.64 ("made from a
# pre-existing machine knit fabric") typed originating. Every good counts as originating, so the set does, but the
# gloves' origin rests on the word typed. Traced through their fabric (6006.21.90, 0.045 kg of the gloves' 0.05 kg) from
# a Guatemalan mill that knit it from yarn spun in Guatemala: from US cotton the yarn, the fabric (Annex 4.1's rule of
# 60.03 through 60.06 excepts all of chapter 52, fiber forward) and the gloves (the rule of 61.13 through 61.17 excepts
# 60.01 through 60.06) are originating, and every good of the set is traced; from Indian cotton none of them is: the
# gloves' fabric is 90.00% of their weight, over the 10% of Article 3.25.7, and the gloves' $1.40 of the set's $10 is
# 14.00%, over the 10% of Article 3.25.9, so the set does not originate.
GUATEMALA_SET_TYPED_EXAMPLE = {"agreement": "CAFTA-DR", "hts": "6117.10.60", "value": "10", "assembled": "1",
                               "set_goods": "6117.10.60, 8.60, knitted cotton scarf, 0.1 kg\n"
                                            "- 5201.00.18, 0.55, raw cotton from India\n"
                                            "6116.92.64, 1.40, knitted cotton gloves, 0.05 kg, originating"}
GUATEMALA_SET_TRACED_EXAMPLE = dict(GUATEMALA_SET_TYPED_EXAMPLE, set_goods=GUATEMALA_SET_TYPED_EXAMPLE["set_goods"] + (
    "\n- 6006.21.90, 0.70, knitted cotton fabric from a Guatemalan mill, 0.045 kg"
    "\n> 6006.21.90, Guatemala, knitted cotton fabric from a Guatemalan mill, 0.045 kg"
    "\n> - 5205.12.10, Guatemala, cotton yarn, 0.045 kg"
    "\n> -- 5201.00.18, United States, raw cotton, 0.045 kg"))
GUATEMALA_SET_INDIA_EXAMPLE = dict(GUATEMALA_SET_TRACED_EXAMPLE, set_goods=GUATEMALA_SET_TRACED_EXAMPLE[
    "set_goods"].replace("United States, raw cotton", "India, raw cotton"))
FABRIC_SET_EXAMPLES = (GUATEMALA_SET_TYPED_EXAMPLE, GUATEMALA_SET_TRACED_EXAMPLE, GUATEMALA_SET_INDIA_EXAMPLE)
# An invented roll of dyed woven fabric of cuprammonium rayon (5408.22.10, 10 kg, adjusted value $1,200) woven and dyed
# in Korea from cuprammonium rayon filament yarn bought in Japan (5403.39.90, 10 kg, $520), worked by hand in
# docs/HOW_IT_WORKS.md. USTR's Annex 4-A prints the rule of 54.08 without that yarn: 5403.39 is in the fabric's own
# chapter and not among the subheadings the rule lets a material come from, and 10 kg of 10 kg is 100%, over the 7%
# of Article 4.2.7, so the fabric entered on 31 July 2024 does not originate. Proclamation 10053 put "cuprammonium
# rayon yarn of subheading 5403.39" among them from August 1, 2024 (USTR, 89 FR 54950), so the same roll entered on
# 1 August 2024 does.
KOREA_CUPRO_EXAMPLE = {"agreement": "KORUS", "hts": "5408.22.10", "value": "1200", "originating": "150",
                       "weight": "10", "entry_date": "2024-07-31",
                       "materials": "5403.39.90, 520, cuprammonium rayon filament yarn from Japan, 10 kg"}
KOREA_CUPRO_AMENDED_EXAMPLE = dict(KOREA_CUPRO_EXAMPLE, entry_date="2024-08-01")
CUPRO_EXAMPLES = (KOREA_CUPRO_EXAMPLE, KOREA_CUPRO_AMENDED_EXAMPLE)
FTA_EXAMPLES = (KOREA_EXAMPLE, GUATEMALA_EXAMPLE) + KOREA_SHIRT_EXAMPLES + (
    KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE, KOREA_SHIRT_UNTICKED_EXAMPLE) + KOREA_SET_EXAMPLES + TRACED_SET_EXAMPLES + \
    YARN_EXAMPLES + FABRIC_EXAMPLES + FABRIC_SET_EXAMPLES + CUPRO_EXAMPLES
# Invented cotton trousers of 6203.42.40 cut and sewn in Guatemala from denim woven in Honduras, worked by hand in
# docs/HOW_IT_WORKS.md. CAFTA-DR Annex 4.1's rule of 6203.41 through 6203.49 excepts woven cotton fabric of 52.08 through
# 52.12 (yarn forward), so denim of 5209.42 that does not originate fails it, and at 0.55 kg of the 0.6 kg shell, the
# component that determines the classification, 91.67%, it is far over the 10% of Article 3.25.7: the trousers fail.
# Marked as originating in Honduras with accumulation ticked, the denim counts as originating (Article 4.5.1); the
# buttons (96.06) and the zipper (96.07) come from another chapter and are not excepted, so the trousers meet the rule.
HONDURAN_DENIM_EXAMPLE = {"agreement": "CAFTA-DR", "hts": "6203.42.40", "value": "14", "originating": "1.5",
                          "weight": "0.6", "assembled": "1",
                          "materials": "5209.42.00, 6.00, cotton denim woven in Honduras, 0.55 kg, Honduras\n"
                                       "9606.22.00, 0.30, metal buttons from China\n9607.11.00, 0.40, zipper from China"}
HONDURAN_DENIM_CUMULATED_EXAMPLE = dict(HONDURAN_DENIM_EXAMPLE, accumulate="1")
# The same denim woven in Mexico: Appendix 4.1-B counts it for a good of chapter 62, from dates its footnote 1 sets.
MEXICAN_DENIM_EXAMPLE = dict(HONDURAN_DENIM_CUMULATED_EXAMPLE, materials=HONDURAN_DENIM_EXAMPLE["materials"].replace(
    "woven in Honduras, 0.55 kg, Honduras", "woven in Mexico, 0.55 kg, Mexico"))
# An invented cable with connectors of 8544.42.90 assembled in Korea, worked by hand in docs/HOW_IT_WORKS.md. KORUS
# Annex 6-A's way 1 asks a change from another heading, and the insulated wire of 8544.49 bought in China does not make
# it ($30 of $100, over the $10 Article 6.6.1 forgives); way 2 asks a change from another subheading, which every
# material makes, and 35% by build-up or 45% by build-down. With the connectors made by another Korean producer listed
# as non-originating: VNM 30 + 25 + 5 = 60, build-down (100 - 60) / 100 = 40.00%, build-up 5 / 100 = 5.00%, both short.
# Marked as originating in Korea with accumulation ticked (Article 6.5.1): VNM 35, build-down 65.00%, so the cable meets
# way 2 (build-up 30.00% is still short of 35%).
KOREAN_CABLE_EXAMPLE = {"agreement": "KORUS", "hts": "8544.42.90", "value": "100", "originating": "5",
                        "materials": "8544.49.30, 30, insulated copper wire from China\n"
                                     "8536.69.40, 25, connectors made by another producer in Korea, Korea\n"
                                     "3926.90.99, 5, plastic cable ties from China"}
KOREAN_CABLE_CUMULATED_EXAMPLE = dict(KOREAN_CABLE_EXAMPLE, accumulate="1")
CUMULATION_EXAMPLES = (HONDURAN_DENIM_EXAMPLE, HONDURAN_DENIM_CUMULATED_EXAMPLE, MEXICAN_DENIM_EXAMPLE,
                       KOREAN_CABLE_EXAMPLE, KOREAN_CABLE_CUMULATED_EXAMPLE)
MAX_WEIGHT = 1e6                # kg
VERDICTS = {"meets": "meets", "fails": "does not meet", "unchecked": "meets, if the conditions below hold,",
            "unread": "cannot be decided here for", "depends": "may or may not meet, depending on which goods of the code it is,"}


def field_name(method):
    return "threshold_" + method.replace(" ", "_").replace("-", "_")


def read(args):
    """(agreement code, Costs, thresholds, materials, unlisted dollars, accumulated materials). ValueError carries
    a message for the page.

    When materials are listed with their codes, the non-originating materials (VNM) default to their sum; a
    larger VNM leaves the difference without a code, a smaller one is refused. With accumulation (the box
    `accumulate`: USMCA Article 4.11.2, KORUS Article 6.5.1, CAFTA-DR Article 4.5.1 and, for a good of chapter 62,
    Appendix 4.1-B), a material marked as originating in a Party counts as originating: its value leaves VNM and
    joins VOM, and it is not tested for the change of classification. A material marked with a country that is not a
    Party is refused, ticked or not (tariff_shift.check_parties). Under USMCA a material whose supplier's figures
    are given and who produced it in Canada, Mexico or the United States counts only the supplier's own non-originating
    materials in VNM (Article 4.11.3, customs/supplier_costs.py); it stays non-originating and is still tested."""
    code = args.get("agreement", "")
    if code not in AGREEMENTS:
        raise ValueError("Choose one of the agreements: %s." % ", ".join(AGREEMENTS))
    materials = tariff_shift.read_materials(args.get("materials", ""))
    set_only = bool((args.get("set_goods") or "").strip()) and not materials
    if not args.get("value", "").strip() or not (args.get("non_originating", "").strip() or materials or set_only):
        raise ValueError("Enter the value of the good and its non-originating materials.")
    amounts = {name: read_number(args.get(name), name.replace("_", " "), 0, MAX_AMOUNT) for name in FIGURES}
    listed = sum(m.value for m in materials)
    vnm = amounts["non_originating"]
    if vnm is None:
        vnm = listed
    elif vnm < listed - 0.005:
        raise ValueError("The materials listed add up to %s, more than the non-originating materials (VNM) "
                         "of %s." % (tariff_shift.figure(listed), tariff_shift.figure(vnm)))
    unlisted = max(vnm - listed, 0.0)
    good = tariff_shift.digits(args.get("hts", "") or "")
    tariff_shift.check_parties(code, good if good.isdigit() else "", materials)
    accumulated = [m for m in materials if m.party] if accumulating(args) else []
    moved = sum(m.value for m in accumulated)
    worked = supplier_costs.moved(supplier_costs.works(code, [m for m in materials if m not in accumulated]))
    costs = Costs(amounts["value"], round(vnm - moved - worked, 6), (amounts["originating"] or 0.0) + moved,
                  amounts["total_cost"], amounts["excluded_costs"] or 0.0)
    thresholds = {method: read_number(args.get(field_name(method)), "%s threshold" % method, 0, 100, default)
                  for method, default in AGREEMENTS[code].thresholds.items()}
    tested = [m for m in materials if m not in accumulated]
    return code, costs, thresholds, tested, unlisted, accumulated


def read_weight(args):
    """kg of the good, or of the component that determines its classification, for de minimis by weight of a textile
    good (USMCA Articles 6.1.2 and 6.1.3); None when blank. ValueError carries a message for the page."""
    weight = read_number(args.get("weight"), "weight of the good or component in kg", 0, MAX_WEIGHT)
    return weight or None


def ticked(args):
    """The box `short_supply`: the user confirms that the materials marked short supply match an entry of KORUS
    Appendix 4-B-1 by their description and HS code."""
    return args.get("short_supply", "") in ("1", "on", "yes")


def read_entry_date(args):
    """The date of entry (YYYY-MM-DD) for Annex 4-B's end and for the rule in force on that date (an amended KORUS
    rule applies from its date, customs/rule_amendments.py); None when blank (today). ValueError for the page."""
    text = (args.get("entry_date") or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError("Enter the date of entry as YYYY-MM-DD, such as 2026-12-01 (got %r)." % text)


def read_set(args, code, store):
    """(SetResult or None, note) of the goods put up in a set for retail sale (KORUS Article 4.2.8, CAFTA-DR Article
    3.25.9), each good with materials traced through its own rule (korus_textiles.assess_set)."""
    if not (args.get("set_goods") or "").strip():
        return None, ""
    if code not in korus_textiles.SET_TERMS:
        return None, ("Only KORUS's and CAFTA-DR's articles on sets (Article 4.2.8 and Article 3.25.9) are stored; "
                      "choose one of them to test the set, or test each good of it on its own.")
    terms = korus_textiles.SET_TERMS[code]
    goods = korus_textiles.read_set(args["set_goods"])
    value = read_number(args.get("set_value"), "%s of the set" % terms.value, 0, MAX_AMOUNT)
    note = ""
    others = [g.label for g in goods if not tariff_shift.is_textile(g.code, code)]
    if others:
        note = ("%s is for textile or apparel goods; %s %s not of chapters 50 to 63, so check that the set is one."
                % (terms.article, ", ".join(others), "is" if len(others) == 1 else "are"))
    if store is None:
        return None, note
    return korus_textiles.assess_set(store.book, goods, value, code, assembled(args), ticked(args),
                                     read_entry_date(args)), note


def read_bought_in(args, code, materials, costs, store):
    """(materials the good's rule tests, Costs, yarn_suppliers.BoughtIn or None, note) once each bought-in material
    with a supplier block (the field `suppliers`) or marked "originating" is counted as its supplier, or the mark, says.
    A material counted as originating leaves the materials tested, and its value moves from VNM to VOM, as accumulation
    does under USMCA. ValueError carries a message for the page."""
    suppliers = yarn_suppliers.read_suppliers(args.get("suppliers", ""))
    note = ""
    if suppliers and code not in yarn_suppliers.PARTIES:
        note = ("A bought-in yarn or fabric is traced to its supplier's yarns and fibers under KORUS and CAFTA-DR; under "
                "%s the supplier block is not applied (mark a material CA, MX or US and tick accumulation instead)." % code)
        suppliers = []
    if not suppliers and not any(m.ticked_originating for m in materials):
        return materials, costs, None, note
    bought = yarn_suppliers.apply(store.book if store is not None else None, materials, suppliers, code)
    if bought.unmatched:
        note = ("No material of the good has the code of %s, so %s not used: give the yarn's or fabric's code on its "
                "material line too." % ("; ".join(s.label for s in bought.unmatched),
                               "it is" if len(bought.unmatched) == 1 else "they are"))
    moved = bought.moved
    costs = replace(costs, non_originating=round(max(costs.non_originating - moved, 0.0), 6),
                    originating=round(costs.originating + moved, 6))
    return bought.tested, costs, bought, note


def accumulating(args):
    return args.get("accumulate", "") in ("1", "on", "yes")


def assembled(args):
    """The box `assembled`: the user states the good was cut (or knit to shape) and sewn or otherwise assembled in the
    territory of the Parties, the condition of most textile rules no code can settle."""
    return args.get("assembled", "") in ("1", "on", "yes")


def assess(args, store=None):
    """Everything the page and the export show, or {"problem": message}."""
    try:
        code, costs, thresholds, materials, unlisted, accumulated = read(args)
        worked = supplier_costs.works(code, materials)
        # VNM as it would be without Article 4.11.3, for the before-and-after on the page, the brief and SharePoint.
        before = replace(costs, non_originating=round(costs.non_originating + supplier_costs.moved(worked), 6)) \
            if worked else None
        supplier_figures = [m for m in materials if m.supplier_vnm is not None]
        work_note = ""
        if supplier_figures and not worked:
            work_note = ("Article 4.11.3 (production in the region on a non-originating material) is USMCA's; under %s "
                         "the supplier's figures on %s are not used." % (code, ", ".join(m.label for m in
                                                                                         supplier_figures)))
        materials, costs, bought, supplier_note = read_bought_in(args, code, materials, costs, store)
        shift, shift_note = None, ""
        entered = read_entry_date(args)
        set_result, set_note = read_set(args, code, store)
        if set_result is not None and not materials:
            # The article on sets decides a set's origin "notwithstanding" the specific rules, so the rule of the set's
            # own code is not applied (each good's own rule is, in assess_set); the set's non-originating goods are its
            # non-originating content when no VNM is typed.
            if not (args.get("non_originating") or "").strip():
                costs = replace(costs, non_originating=set_result.non_originating)
            unlisted = 0.0
            shift_note = ("%s decides the set's origin, notwithstanding the specific rules of origin of %s; each good "
                          "given with its materials is traced through the rule of its own code above." % (
                              set_result.article, "Annex 4-A" if code == "KORUS" else "Annex 4.1"))
        elif args.get("hts", "").strip():
            if store is not None:
                shift = tariff_shift.assess(store.book, args["hts"], materials, costs, unlisted, accumulated,
                                            read_weight(args), agreement=code, assembled=assembled(args),
                                            ticked=ticked(args), entered=entered)
        elif materials:
            shift_note = "Enter the good's HTS code to test the materials against the rule of origin of that code."
        vehicle, vehicle_note = None, ""
        if automotive.wanted(args):
            if code != "USMCA":
                vehicle_note = "The automotive Appendix is part of USMCA; choose USMCA to run its tests."
            elif store is not None:
                vehicle = automotive.assess(args, costs, store.book, tariff_shift.digits(args.get("hts", "")))
    except (ValueError, ContentError) as exc:
        return {"problem": str(exc)}
    tests, skipped = qualify(costs, thresholds)
    tests_before = qualify(before, thresholds)[0] if before is not None else []
    # VNM and VOM as they would be with the accumulation box unticked, for the brief's slide on cumulation.
    moved = round(sum(m.value for m in accumulated), 6)
    uncounted = replace(costs, non_originating=round(costs.non_originating + moved, 6),
                        originating=round(costs.originating - moved, 6)) if accumulated else None
    articles = getattr(store, "usmca_articles", "") if store is not None else ""
    good = shift.good if shift is not None else tariff_shift.digits(args.get("hts", "") or "")
    cumulated = [(m, tariff_shift.cumulation_for(code, good, m.party)) for m in accumulated]
    cumulated = [{"material": m, "cumulation": c, "country": tariff_shift.COUNTRIES[m.party],
                  "quote": tariff_shift.cumulation_quote(store.book, c, articles) if store is not None else ""}
                 for m, c in cumulated]
    return {"problem": None, "code": code, "agreement": AGREEMENTS[code], "costs": costs, "tests": tests,
            "supplier_work": worked, "costs_before_4_11_3": before, "tests_before_4_11_3": tests_before,
            "work_note": work_note,
            "article_4_11_3": usmca.article_paragraph(articles, "4.11", 3) if worked and articles else "",
            "skipped": skipped, "passing": [t.score.method for t in tests if t.passes], "shift": shift,
            "shift_note": shift_note, "materials": materials, "unlisted": unlisted, "accumulated": accumulated,
            "cumulated": cumulated, "cumulation": tariff_shift.CUMULATION[code], "costs_without_cumulation": uncounted,
            "tests_without_cumulation": qualify(uncounted, thresholds)[0] if uncounted is not None else [],
            "accumulate": accumulating(args), "marked": [m for m in materials if m.party], "vehicle": vehicle,
            "bought_in": bought, "supplier_note": supplier_note,
            "vehicle_note": vehicle_note, "set": set_result, "set_note": set_note, "ticked": ticked(args),
            "entered": entered,
            "short_supply_terms": korus_textiles.provisions(store.book) if store is not None and code == "KORUS" else {},
            "textile_terms": tariff_shift.korus_textile_terms(store.book, shift.good)
            if shift is not None and code == "KORUS" else {}}


def shift_rows(result):
    """CSV rows for the product-specific rule: one per way to qualify."""
    shift = result.get("shift")
    if not shift:
        return []
    rows = []
    for rule_result in shift.rules:
        rule = rule_result.rule
        for r in rule_result.results:
            name = "rule %s%s, way %d of %d" % (rule.printed, " (%s)" % rule.scope if rule.scope else "",
                                               r.alternative.position, len(rule_result.results))
            rows.append([result["code"], name, r.alternative.text, "", "", r.status, "", "",
                         " | ".join(r.lines + r.caveats)])
    return rows


def vehicle_rows(result):
    """CSV rows for the automotive Appendix: one per test, steel and aluminum each on its own row."""
    vehicle = result.get("vehicle")
    if not vehicle:
        return []
    return [[result["code"], "Appendix: %s" % test, "", figure.rstrip("%"), asked, status, "", "", ""]
            for test, figure, asked, status in automotive.rows(vehicle)]


def origin_pages(store=None):
    pages = Blueprint("origin", __name__)

    @pages.get("/origin")
    def page():
        example = not request.args
        args = EXAMPLE if example else request.args
        result = assess(args, store)
        chart = "" if result["problem"] else charts.paired_bars(
            "Regional value content and the threshold of each method",
            [(t.score.method, t.score.content, t.threshold) for t in result["tests"]], ("content", "threshold"))
        given = request.args.to_dict()
        given.pop("accumulate", None)
        compare = [dict(e) for e in (SHIFT_EXAMPLE, ITEM_EXAMPLE, RENUMBERED_EXAMPLE, TEXTILE_EXAMPLE) + AUTO_EXAMPLES
                   + FTA_EXAMPLES + SUPPLIER_EXAMPLES + CUMULATION_EXAMPLES]
        for e in compare:
            for box in ("assembled", "short_supply", "accumulate"):
                e.pop(box, None)
        for box in ("assembled", "short_supply"):
            given.pop(box, None)
        invented = example or given in compare
        return render_template("origin.html", result=result, args=args, example=invented, agreements=AGREEMENTS,
                               methods=METHODS, figures=FIGURES, field_name=field_name, chart=chart,
                               shift_example=SHIFT_EXAMPLE, item_example=ITEM_EXAMPLE,
                               renumbered_example=RENUMBERED_EXAMPLE, textile_example=TEXTILE_EXAMPLE,
                               auto_example=AUTO_EXAMPLE, auto_steel_example=AUTO_STEEL_EXAMPLE,
                               auto_lvc_example=AUTO_LVC_EXAMPLE, truck_example=TRUCK_EXAMPLE,
                               korea_example=KOREA_EXAMPLE, guatemala_example=GUATEMALA_EXAMPLE,
                               shirt_examples=KOREA_SHIRT_EXAMPLES,
                               short_supply_examples=(KOREA_SHIRT_SHORT_SUPPLY_EXAMPLE, KOREA_SHIRT_UNTICKED_EXAMPLE),
                               set_examples=KOREA_SET_EXAMPLES, traced_set_examples=TRACED_SET_EXAMPLES,
                               yarn_examples=YARN_EXAMPLES, fabric_examples=FABRIC_EXAMPLES,
                               fabric_set_examples=FABRIC_SET_EXAMPLES, cupro_examples=CUPRO_EXAMPLES, supplier_examples=SUPPLIER_EXAMPLES,
                               bought_parties=yarn_suppliers.PARTIES,
                               vehicles=automotive.VEHICLES, vehicle_rows=automotive.rows,
                               core_parts=store.book.core_parts() if store else [],
                               appendix_source=store.appendix_citation() if store else None,
                               parties=tariff_shift.COUNTRIES, cumulation_examples=CUMULATION_EXAMPLES,
                               verdicts=VERDICTS, dotted=tariff_shift.dotted,
                               rules_source=store.origin_rules_citation() if store else None,
                               sources={code: store.origin_rules_citation(code) for code in AGREEMENTS} if store else {},
                               terms=tariff_shift.TERMS)

    @pages.get("/export/origin.csv")
    def export():
        result = assess(request.args, store)
        if result["problem"]:
            return Response(result["problem"], status=400, mimetype="text/plain")
        rows = [[result["code"], t.score.method, t.score.formula, round(t.score.content, 4), t.threshold,
                 "yes" if t.passes else "no", t.score.counted, round(t.score.margin(t.threshold), 2), ""]
                for t in result["tests"]]
        rows += [[result["code"], method, reason, "", "", "not scored", "", "", ""] for method, reason in result["skipped"]]
        rows += shift_rows(result)
        rows += vehicle_rows(result)
        return csv_response("regional_value_content.csv", [
            "agreement", "method", "formula", "content_percent", "threshold_percent", "passes",
            "material_counted", "margin_usd", "findings"], rows)

    @pages.get("/export/origin.xlsx")
    def export_workbook():
        result = assess(request.args, store)
        if result["problem"]:
            return Response(result["problem"], status=400, mimetype="text/plain")
        if not result["shift"] and not result["set"]:
            return Response("The origin workbook is for a good with its HTS code: enter the good's code.", status=400,
                            mimetype="text/plain")
        name = "%s_origin_%s.xlsx" % (result["code"].lower().replace("-", "_"),
                                      result["shift"].good if result["shift"] else "set")
        return Response(origin_workbook.origin_workbook(store, result), mimetype=MIMETYPE,
                        headers={"Content-Disposition": 'attachment; filename="%s"' % name})

    @pages.get("/export/origin.pptx")
    def export_deck():
        result = assess(request.args, store)
        if result["problem"]:
            return Response(result["problem"], status=400, mimetype="text/plain")
        name = "origin_brief_%s.pptx" % (result["shift"].good if result["shift"] else
                                         "set" if result["set"] else result["code"].lower())
        return Response(origin_deck.origin_deck(store, result), mimetype=origin_deck.MIMETYPE,
                        headers={"Content-Disposition": 'attachment; filename="%s"' % name})

    return pages
