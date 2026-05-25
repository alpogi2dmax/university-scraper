"""
UC Berkeley — Program Name + Credential Cleanup
Updates subject codes to full names and adds credentials.

Run:
    python3 berkeley_cleanup.py --test   # show changes, no writes
    python3 berkeley_cleanup.py          # apply updates
"""

import os
import sys
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

# Format: "CODE": ("Full Name", "Credential")
# X-prefixed codes are cross-listed versions — same name/credential as base
PROGRAMS = {
    "AEROENG": ("Aerospace Engineering",                    "BS"),
    "AEROSPC": ("Aerospace Studies",                        ""),
    "AFRICAM": ("African American Studies",                 "BA"),
    "AGRS":    ("Agricultural and Resource Economics",      "BS"),
    "AHMA":    ("Art History and Museum Studies",           "BA"),
    "ALTAIC":  ("Altaic Languages",                        "BA"),
    "AMERSTD": ("American Studies",                         "BA"),
    "ANTHRO":  ("Anthropology",                             "BA"),
    "ARABIC":  ("Arabic",                                   "BA"),
    "ARCH":    ("Architecture",                             "BArch"),
    "ARESEC":  ("Area Studies",                             "BA"),
    "ARMENI":  ("Armenian",                                 "BA"),
    "ART":     ("Art",                                      "BFA"),
    "ASAMST":  ("Asian American Studies",                   "BA"),
    "ASIANST": ("Asian Studies",                            "BA"),
    "AST":     ("Applied Science and Technology",           "BS"),
    "ASTRON":  ("Astronomy",                                "BS"),
    "BANGLA":  ("Bangla",                                   "BA"),
    "BIOENG":  ("Bioengineering",                           "BS"),
    "BIOLOGY": ("Biology",                                  "BS"),
    "BIOPHY":  ("Biophysics",                               "BS"),
    "BOSCRSR": ("Bosnian/Croatian/Serbian",                 "BA"),
    "BUDDSTD": ("Buddhist Studies",                         "BA"),
    "BULGARI": ("Bulgarian",                                "BA"),
    "BURMESE": ("Burmese",                                  "BA"),
    "CATALAN": ("Catalan",                                  "BA"),
    "CDSS":    ("Computing, Data Science, and Society",     "BS"),
    "CELTIC":  ("Celtic Studies",                           "BA"),
    "CHEM":    ("Chemistry",                                "BS"),
    "CHICANO": ("Chicano Studies",                          "BA"),
    "CHINESE": ("Chinese",                                  "BA"),
    "CHMENG":  ("Chemical Engineering",                     "BE"),
    "CIVENG":  ("Civil Engineering",                        "BS"),
    "CLASSIC": ("Classics",                                 "BA"),
    "CMPBIO":  ("Computational Biology",                    "BS"),
    "COGSCI":  ("Cognitive Science",                        "BS"),
    "COLWRIT": ("College Writing",                          ""),
    "COMLIT":  ("Comparative Literature",                   "BA"),
    "COMPBIO": ("Computational Biology",                    "BS"),
    "COMPSCI": ("Computer Science",                         "BS"),
    "COMPSS":  ("Computer Science and Society",             "BS"),
    "CPH":     ("Community Public Health",                  "BS"),
    "CRITTH":  ("Critical Theory",                          "BA"),
    "CRWRIT":  ("Creative Writing",                         "BA"),
    "CSOL":    ("Cybersecurity",                            "BS"),
    "CUNEIF":  ("Cuneiform",                                "BA"),
    "CYBER":   ("Cybersecurity",                            "BS"),
    "CYPLAN":  ("City and Regional Planning",               "BS"),
    "CZECH":   ("Czech",                                    "BA"),
    "DANISH":  ("Danish",                                   "BA"),
    "DATA":    ("Data Science",                             "BS"),
    "DATASCI": ("Data Science",                             "BS"),
    "DEMOG":   ("Demography",                               "BA"),
    "DESINV":  ("Design and Innovation",                    "BS"),
    "DEVENG":  ("Development Engineering",                  "BS"),
    "DEVP":    ("Development Practice",                     "BS"),
    "DEVSTD":  ("Development Studies",                      "BA"),
    "DIGHUM":  ("Digital Humanities",                       "BA"),
    "DISSTD":  ("Disability Studies",                       "BA"),
    "DRAART":  ("Drama and Art",                            "BA"),
    "DRMART":  ("Dramatic Art",                             "BA"),
    "DUTCH":   ("Dutch",                                    "BA"),
    "EALANG":  ("East Asian Languages",                     "BA"),
    "ECON":    ("Economics",                                "BA"),
    "EDSTEM":  ("Education in STEM",                        "BS"),
    "EDUC":    ("Education",                                "BA"),
    "EECS":    ("Electrical Engineering and Computer Science", "BS"),
    "EGYPT":   ("Egyptology",                               "BA"),
    "ELENG":   ("Electrical Engineering",                   "BS"),
    "ENERES":  ("Energy and Resources",                     "BS"),
    "ENGIN":   ("Engineering",                              "BS"),
    "ENGLISH": ("English",                                  "BA"),
    "ENVDES":  ("Environmental Design",                     "BS"),
    "ENVECON": ("Environmental Economics and Policy",       "BS"),
    "ENVSCI":  ("Environmental Sciences",                   "BS"),
    "EPS":     ("Earth and Planetary Science",              "BS"),
    "ESPM":    ("Environmental Science, Policy, and Management", "BS"),
    "ETHGRP":  ("Ethnic Group Studies",                     "BA"),
    "ETHSTD":  ("Ethnic Studies",                           "BA"),
    "EURAST":  ("Eurasian and East European Studies",       "BA"),
    "EUST":    ("European Studies",                         "BA"),
    "EWMBA":   ("Business Administration",                  "MBA"),
    "FILIPN":  ("Filipino",                                 "BA"),
    "FILM":    ("Film",                                     "BA"),
    "FINNISH": ("Finnish",                                  "BA"),
    "FLDSTD":  ("Field Studies",                            ""),
    "FOLKLOR": ("Folklore",                                 "BA"),
    "FRENCH":  ("French",                                   "BA"),
    "GEOG":    ("Geography",                                "BS"),
    "GERMAN":  ("German",                                   "BA"),
    "GLOBAL":  ("Global Studies",                           "BA"),
    "GMS":     ("Global Management Studies",                "BS"),
    "GPP":     ("Global Policy and Planning",               "BS"),
    "GREEK":   ("Greek",                                    "BA"),
    "GSPDP":   ("Global Studies",                           "BA"),
    "GWS":     ("Gender and Women's Studies",               "BA"),
    "HARTSCI": ("Arts and Sciences",                        ""),
    "HEBREW":  ("Hebrew",                                   "BA"),
    "HINDI":   ("Hindi",                                    "BA"),
    "HINURD":  ("Hindi-Urdu",                               "BA"),
    "HISTART": ("History of Art",                           "BA"),
    "HISTORY": ("History",                                  "BA"),
    "HMEDSCI": ("Health and Medical Sciences",              "BS"),
    "HUM":     ("Humanities",                               "BA"),
    "HUNGARI": ("Hungarian",                                "BA"),
    "IAS":     ("International and Area Studies",           "BA"),
    "ICELAND": ("Icelandic",                                "BA"),
    "IDS":     ("Interdisciplinary Studies",                "BA"),
    "ILA":     ("Interdisciplinary Language Arts",          "BA"),
    "INDENG":  ("Industrial Engineering and Operations Research", "BS"),
    "INDONES": ("Indonesian",                               "BA"),
    "INFO":    ("Information",                              "BS"),
    "INTEGBI": ("Integrative Biology",                      "BS"),
    "IRANIAN": ("Iranian Studies",                          "BA"),
    "ISF":     ("Interdisciplinary Studies Field",          "BA"),
    "ITALIAN": ("Italian",                                  "BA"),
    "JAPAN":   ("Japanese",                                 "BA"),
    "JEWISH":  ("Jewish Studies",                           "BA"),
    "JOURN":   ("Journalism",                               "BA"),
    "KHMER":   ("Khmer",                                    "BA"),
    "KOREAN":  ("Korean",                                   "BA"),
    "LANPRO":  ("Language Pro",                             ""),
    "LATAMST": ("Latin American Studies",                   "BA"),
    "LATIN":   ("Latin",                                    "BA"),
    "LDARCH":  ("Landscape Architecture",                   "BLA"),
    "LEGALST": ("Legal Studies",                            "BA"),
    "LGBT":    ("LGBTQ Studies",                            "BA"),
    "LINGUIS": ("Linguistics",                              "BA"),
    "LS":      ("Letters and Science",                      ""),
    "MALAYI":  ("Malay-Indonesian",                         "BA"),
    "MANCHU":  ("Manchu",                                   "BA"),
    "MATH":    ("Mathematics",                              "BS"),
    "MATSCI":  ("Materials Science and Engineering",        "BS"),
    "MBA":     ("Business Administration",                  "MBA"),
    "MCELLBI": ("Molecular and Cell Biology",               "BS"),
    "MDGRK":   ("Medieval Greek",                           "BA"),
    "MECENG":  ("Mechanical Engineering",                   "BS"),
    "MEDIAST": ("Media Studies",                            "BA"),
    "MEDST":   ("Medieval Studies",                         "BA"),
    "MELC":    ("Middle Eastern Languages and Cultures",    "BA"),
    "MESTU":   ("Middle Eastern Studies",                   "BA"),
    "MFE":     ("Financial Engineering",                    "MFE"),
    "MILAFF":  ("Military Affairs",                         ""),
    "MILSCI":  ("Military Science",                         ""),
    "MONGOLN": ("Mongolian",                                "BA"),
    "MPS":     ("Master of Public Policy",                  ""),
    "MUSIC":   ("Music",                                    "BA"),
    "NATAMST": ("Native American Studies",                  "BA"),
    "NATRES":  ("Natural Resources",                        "BS"),
    "NAVSCI":  ("Naval Science",                            ""),
    "NESTUD":  ("Near Eastern Studies",                     "BA"),
    "NEU":     ("Neuroscience",                             "BS"),
    "NEUROSC": ("Neuroscience",                             "BS"),
    "NORWEGN": ("Norwegian",                                "BA"),
    "NSE":     ("Nuclear Science and Engineering",          "BS"),
    "NUCENG":  ("Nuclear Engineering",                      "BS"),
    "NUSCTX":  ("Nutritional Sciences and Toxicology",      "BS"),
    "NWMEDIA": ("New Media",                                "BA"),
    "OPTOM":   ("Optometry",                                "BS"),
    "PACS":    ("Peace and Conflict Studies",               "BA"),
    "PBHLTH":  ("Public Health",                            "BS"),
    "PERSIAN": ("Persian",                                  "BA"),
    "PHDBA":   ("Business Administration",                  "PhD"),
    "PHILOS":  ("Philosophy",                               "BA"),
    "PHYSED":  ("Physical Education",                       ""),
    "PHYSICS": ("Physics",                                  "BS"),
    "PLANTBI": ("Plant Biology",                            "BS"),
    "POLECON": ("Political Economy",                        "BA"),
    "POLISH":  ("Polish",                                   "BA"),
    "POLSCI":  ("Political Science",                        "BA"),
    "PORTUG":  ("Portuguese",                               "BA"),
    "PSYCH":   ("Psychology",                               "BA"),
    "PUBAFF":  ("Public Affairs",                           "BA"),
    "PUBPOL":  ("Public Policy",                            "BA"),
    "PUNJABI": ("Punjabi",                                  "BA"),
    "QTP":     ("Quantitative Methods",                     ""),
    "RDEV":    ("Regional Development",                     "BS"),
    "RELIGST": ("Religious Studies",                        "BA"),
    "RHETOR":  ("Rhetoric",                                 "BA"),
    "ROMANI":  ("Romanian",                                 "BA"),
    "ROMPHL":  ("Romance Philology",                        "BA"),
    "RUSSIAN": ("Russian",                                  "BA"),
    "SANSKR":  ("Sanskrit",                                 "BA"),
    "SASIAN":  ("South Asian Studies",                      "BA"),
    "SCANDIN": ("Scandinavian",                             "BA"),
    "SCMATHE": ("Scientific and Mathematical Education",    "BS"),
    "SEASIAN": ("Southeast Asian Studies",                  "BA"),
    "SEMITIC": ("Semitic Languages",                        "BA"),
    "SLAVIC":  ("Slavic Languages and Literatures",         "BA"),
    "SOCIOL":  ("Sociology",                                "BA"),
    "SOCSCI":  ("Social Sciences",                          "BA"),
    "SOCWEL":  ("Social Welfare",                           "BSW"),
    "SPANISH": ("Spanish",                                  "BA"),
    "SSEASN":  ("Southeast Asian Studies",                  "BA"),
    "STAT":    ("Statistics",                               "BS"),
    "STRELIG": ("Study of Religion",                        "BA"),
    "STS":     ("Science, Technology, and Society",         "BA"),
    "STUDIES": ("Studies",                                  "BA"),
    "SWEDISH": ("Swedish",                                  "BA"),
    "TAGALG":  ("Tagalog",                                  "BA"),
    "TAMIL":   ("Tamil",                                    "BA"),
    "TELUGU":  ("Telugu",                                   "BA"),
    "THAI":    ("Thai",                                     "BA"),
    "THEATER": ("Theater, Dance, and Performance Studies",  "BA"),
    "TIBETAN": ("Tibetan",                                  "BA"),
    "TURKISH": ("Turkish",                                  "BA"),
    "UGBA":    ("Business Administration",                  "BS"),
    "UGIS":    ("Undergraduate Interdisciplinary Studies",  "BA"),
    "UKRAINI": ("Ukrainian",                                "BA"),
    "URDU":    ("Urdu",                                     "BA"),
    "VIETNMS": ("Vietnamese",                               "BA"),
    "VISSCI":  ("Vision Science",                           "BS"),
    "VISSTD":  ("Visual Studies",                           "BA"),
    # X-prefixed cross-listed versions
    "XAFRICA": ("African American Studies",                 "BA"),
    "XAGRS":   ("Agricultural and Resource Economics",      "BS"),
    "XAMRSTD": ("American Studies",                         "BA"),
    "XANTHRO": ("Anthropology",                             "BA"),
    "XART":    ("Art",                                      "BFA"),
    "XASAMST": ("Asian American Studies",                   "BA"),
    "XASTRON": ("Astronomy",                                "BS"),
    "XCHEM":   ("Chemistry",                                "BS"),
    "XCOLWRI": ("College Writing",                          ""),
    "XCOMLIT": ("Comparative Literature",                   "BA"),
    "XENGLIS": ("English",                                  "BA"),
    "XEPS":    ("Earth and Planetary Science",              "BS"),
    "XESPM":   ("Environmental Science, Policy, and Management", "BS"),
    "XETHSTD": ("Ethnic Studies",                           "BA"),
    "XFILM":   ("Film",                                     "BA"),
    "XGEOG":   ("Geography",                                "BS"),
    "XGLOBAL": ("Global Studies",                           "BA"),
    "XGWS":    ("Gender and Women's Studies",               "BA"),
    "XHISTAR": ("History of Art",                           "BA"),
    "XHISTOR": ("History",                                  "BA"),
    "XINTEGB": ("Integrative Biology",                      "BS"),
    "XLEGALS": ("Legal Studies",                            "BA"),
    "XLINGUI": ("Linguistics",                              "BA"),
    "XLS":     ("Letters and Science",                      ""),
    "XMATH":   ("Mathematics",                              "BS"),
    "XMBA":    ("Business Administration",                  "MBA"),
    "XMCELLB": ("Molecular and Cell Biology",               "BS"),
    "XMUSIC":  ("Music",                                    "BA"),
    "XPHILOS": ("Philosophy",                               "BA"),
    "XPOLSCI": ("Political Science",                        "BA"),
    "XPSYCH":  ("Psychology",                               "BA"),
    "XRHETOR": ("Rhetoric",                                 "BA"),
    "XSEASIA": ("Southeast Asian Studies",                  "BA"),
    "XSOCIOL": ("Sociology",                                "BA"),
    "XSTAT":   ("Statistics",                               "BS"),
    "XTHEATR": ("Theater, Dance, and Performance Studies",  "BA"),
    "YIDDISH": ("Yiddish",                                  "BA"),
    "ZOOLOGY": ("Zoology",                                  "BS"),
}


def main(test_mode=False):
    res = supabase.table("schools").select("id").eq(
        "name", "University of California, Berkeley"
    ).execute()
    if not res.data:
        print("ERROR: UC Berkeley not found in schools table")
        return
    school_id = res.data[0]["id"]
    print(f"School ID: {school_id}")

    res = supabase.table("programs").select("id, name").eq(
        "school_id", school_id
    ).execute()
    programs = res.data
    print(f"Found {len(programs)} programs\n")

    updated = 0
    skipped = 0
    unknown = []

    for prog in programs:
        old_name = prog["name"]
        entry    = PROGRAMS.get(old_name)

        if not entry:
            unknown.append(old_name)
            skipped += 1
            continue

        new_name, credential = entry
        update = {}
        if old_name != new_name:
            update["name"] = new_name
        if credential is not None:
            update["credential"] = credential

        if not update:
            skipped += 1
            continue

        label = f"{old_name} → {new_name}" if old_name != new_name else old_name
        print(f"  {label:60s} [{credential}]")

        if not test_mode:
            for attempt in range(3):
                try:
                    supabase.table("programs").update(update).eq("id", prog["id"]).execute()
                    break
                except Exception as e:
                    if attempt == 2:
                        print(f"    ERROR: {e}")
                    else:
                        time.sleep(2 ** attempt)
            time.sleep(0.15)
        updated += 1

    print(f"\n{'[TEST] ' if test_mode else ''}Updated: {updated}, Skipped: {skipped}")
    if unknown:
        print(f"\nStill unknown ({len(unknown)}):")
        for code in sorted(unknown):
            print(f'  "{code}": ("", ""),')


if __name__ == "__main__":
    test_mode = "--test" in sys.argv
    main(test_mode)