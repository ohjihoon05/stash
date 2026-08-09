#!/usr/bin/env python3
"""
Auto Tag Extractor for Stash
Parses scene filenames to extract and create Studios/Performers, then runs Auto Tag.

DEPRECATED-ISH: prefer the `pathParser` community plugin (Settings -> Plugins),
which does the same filename->metadata mapping with configurable rules and a
preview mode. This script's heuristic parser can create garbage performers.

Usage:
    python auto_tag_extractor.py            # dry-run: only prints what WOULD be created
    python auto_tag_extractor.py --apply    # actually creates studios/performers + runs Auto Tag
"""

import argparse
import os
import sys

import requests
import re

STASH_URL = os.environ.get("STASH_URL", "http://localhost:9090") + "/graphql"

def graphql(query, variables=None):
    """Execute GraphQL query"""
    response = requests.post(STASH_URL, json={"query": query, "variables": variables or {}}, timeout=30)
    result = response.json()
    if "errors" in result:
        print(f"    [GraphQL ERROR] {result['errors']}")
    return result

def get_all_scenes():
    """Fetch all scenes from Stash"""
    query = """
    query($page: Int!) {
        findScenes(filter: {per_page: 100, page: $page}) {
            count
            scenes {
                id
                files { basename path }
            }
        }
    }
    """
    all_scenes = []
    page = 1
    while True:
        result = graphql(query, {"page": page})
        find_scenes = (result.get("data") or {}).get("findScenes")
        if not find_scenes:
            print("    [ERROR] Could not fetch scenes — is Stash running and reachable at "
                  f"{STASH_URL}? (auth enabled needs an ApiKey header)")
            sys.exit(1)
        scenes = find_scenes["scenes"]
        if not scenes:
            break
        all_scenes.extend(scenes)
        if len(all_scenes) >= find_scenes["count"]:
            break
        page += 1
    return all_scenes

def parse_standard_format(filename):
    """
    Parse: studio.YY.MM.DD.performer.name.title.XXX.resolution.mp4
    Example: herlimit.25.10.06.ember.snow.and.alexia.anders.boss.double.fucks...
    """
    # Remove extension and common suffixes
    name = re.sub(r'\.(mp4|mkv|avi|wmv)$', '', filename, flags=re.I)
    name = re.sub(r'\.(xxx|1080p|2160p|4k|720p).*$', '', name, flags=re.I)

    # Pattern: studio.YY.MM.DD.rest
    match = re.match(r'^([a-z]+)\.(\d{2})\.(\d{2})\.(\d{2})\.(.+)$', name, re.I)
    if match:
        studio = match.group(1)
        rest = match.group(5)

        # Extract performers (usually before action words)
        # Common patterns: "name.and.name2.action" or just "name.action"
        performers = extract_performers_from_rest(rest)

        return {
            "studio": format_name(studio),
            "performers": performers
        }
    return None

def parse_onlyfans_format(filename):
    """
    Parse: OnlyFans - Performer Name - Title.mp4
    or: onlyfans.2025.performer.name.title.mp4
    """
    # Format 1: OnlyFans - Performer - Title
    match = re.match(r'^OnlyFans\s*-\s*([^-]+)\s*-\s*.+\.mp4$', filename, re.I)
    if match:
        performer = match.group(1).strip()
        return {
            "studio": "OnlyFans",
            "performers": [format_name(performer)]
        }

    # Format 2: onlyfans.2025.performer.name.title
    match = re.match(r'^onlyfans\.(\d{2,4})\.(?:\d{2}\.\d{2}\.)?(.+)$', filename, re.I)
    if match:
        rest = match.group(2)
        performers = extract_performers_from_rest(rest)
        return {
            "studio": "OnlyFans",
            "performers": performers
        }

    return None

def parse_bracketed_format(filename):
    """
    Parse: [Studio.com] Performer Name - Title.mp4
    """
    match = re.match(r'^\[([^\]]+)\]\s*([^-]+)\s*-\s*.+\.mp4$', filename, re.I)
    if match:
        studio = match.group(1).replace('.com', '').replace('.net', '').strip()
        performer = match.group(2).strip()
        return {
            "studio": format_name(studio),
            "performers": [format_name(performer)]
        }
    return None

def parse_legalporno_format(filename):
    """
    Parse: LegalPorno - Performer (date).mp4
    """
    match = re.match(r'^(LegalPorno|Pornbox)\s*-\s*([^(]+)', filename, re.I)
    if match:
        studio = match.group(1).strip()
        performer = match.group(2).strip()
        return {
            "studio": format_name(studio),
            "performers": [format_name(performer)]
        }
    return None

def extract_performers_from_rest(rest):
    """Extract performer names from the rest of filename"""
    performers = []

    # Split by dots
    parts = rest.lower().replace('-', '.').split('.')

    # Action/title keywords that indicate end of performer names
    action_words = {
        'boss', 'gets', 'fucks', 'fucking', 'fucked', 'sucks', 'sucking',
        'rides', 'riding', 'takes', 'taking', 'loves', 'wants', 'needs',
        'blonde', 'brunette', 'redhead', 'milf', 'teen', 'pawg', 'bbc',
        'anal', 'creampie', 'blowjob', 'deepthroat', 'gangbang', 'threesome',
        'pov', 'hardcore', 'interracial', 'lesbian', 'solo', 'masturbation',
        'squirt', 'facial', 'cum', 'swallow', 'dp', 'dap', 'raw', 'home',
        'hot', 'sexy', 'young', 'old', 'big', 'small', 'huge', 'tight',
        'perfect', 'beautiful', 'gorgeous', 'stunning', 'amazing',
        'hotwife', 'wife', 'hubby', 'husband', 'boyfriend', 'girlfriend',
        'step', 'mom', 'dad', 'sister', 'brother', 'daughter', 'son',
        'new', 'first', 'best', 'real', 'amateur', 'professional',
        'hiding', 'her', 'his', 'their', 'my', 'our', 'your',
        'vacation', 'theme', 'park', 'hotel', 'beach', 'pool', 'shower',
        'fit', 'hungry', 'stretched', 'filled', 'dangerous', 'encounter',
        'give', 'treat', 'agent', 'makima', 'fubuki', 'date', 'night',
        'way', 'spend', 'sunday', 'bride', 'watches', 'front', 'filling'
    }

    # Collect name parts until we hit an action word
    name_parts = []
    current_name = []

    for part in parts:
        if part in action_words or len(part) <= 1:
            if current_name:
                name = ' '.join(current_name)
                if len(name) > 2:
                    performers.append(format_name(name))
                current_name = []
            continue

        if part == 'and':
            if current_name:
                name = ' '.join(current_name)
                if len(name) > 2:
                    performers.append(format_name(name))
                current_name = []
        else:
            current_name.append(part)

    # Don't forget last name
    if current_name:
        name = ' '.join(current_name)
        if len(name) > 2:
            performers.append(format_name(name))

    return performers[:3]  # Max 3 performers

def format_name(name):
    """Format name properly (Title Case)"""
    name = name.strip()
    # Handle dots and underscores
    name = name.replace('.', ' ').replace('_', ' ')
    # Title case
    name = ' '.join(word.capitalize() for word in name.split())
    return name

def parse_filename(filename):
    """Try all parsing methods"""
    parsers = [
        parse_onlyfans_format,
        parse_bracketed_format,
        parse_legalporno_format,
        parse_standard_format,
    ]

    for parser in parsers:
        result = parser(filename)
        if result:
            return result

    return None

def create_studio(name):
    """Create a studio in Stash"""
    query = """
    mutation($name: String!) {
        studioCreate(input: { name: $name }) {
            id
            name
        }
    }
    """
    result = graphql(query, {"name": name})
    if "errors" in result:
        return None
    return result.get("data", {}).get("studioCreate")

def create_performer(name):
    """Create a performer in Stash"""
    query = """
    mutation($name: String!) {
        performerCreate(input: { name: $name }) {
            id
            name
        }
    }
    """
    result = graphql(query, {"name": name})
    if "errors" in result:
        return None
    return result.get("data", {}).get("performerCreate")

def run_auto_tag():
    """Run Auto Tag task"""
    query = """
    mutation {
        metadataAutoTag(input: {})
    }
    """
    return graphql(query)

def main():
    parser = argparse.ArgumentParser(description="Parse filenames and create Studios/Performers in Stash")
    parser.add_argument("--apply", action="store_true",
                        help="actually create studios/performers and run Auto Tag (default is dry-run)")
    args = parser.parse_args()

    print("=" * 60)
    print("Stash Auto Tag Extractor" + ("" if args.apply else "  [DRY-RUN]"))
    print("=" * 60)
    if not args.apply:
        print("Dry-run mode: nothing will be written. Re-run with --apply to create.")

    # Step 1: Get all scenes
    print("\n[1/4] Fetching scenes from Stash...")
    scenes = get_all_scenes()
    print(f"    Found {len(scenes)} scenes")

    # Step 2: Parse filenames
    print("\n[2/4] Parsing filenames...")
    studios = set()
    performers = set()
    parsed_count = 0

    for scene in scenes:
        for f in scene.get("files", []):
            basename = f.get("basename", "")
            result = parse_filename(basename)
            if result:
                parsed_count += 1
                if result.get("studio"):
                    studios.add(result["studio"])
                for p in result.get("performers", []):
                    performers.add(p)

    print(f"    Parsed {parsed_count}/{len(scenes)} scenes")
    print(f"    Found {len(studios)} unique studios")
    print(f"    Found {len(performers)} unique performers")

    # Show what we found
    print("\n--- Studios ---")
    for s in sorted(studios):
        print(f"    - {s}")

    print("\n--- Performers (first 30) ---")
    for p in sorted(performers)[:30]:
        print(f"    - {p}")
    if len(performers) > 30:
        print(f"    ... and {len(performers) - 30} more")

    if not args.apply:
        print("\n[3/4] Skipped (dry-run) — would create the studios/performers listed above.")
        print("[4/4] Skipped (dry-run) — would run Auto Tag.")
        print("\nRe-run with --apply to write to Stash.")
        return

    # Step 3: Create in Stash
    print("\n[3/4] Creating studios and performers in Stash...")

    created_studios = 0
    for studio in sorted(studios):
        result = create_studio(studio)
        if result:
            created_studios += 1
            print(f"    [OK] Studio: {studio}")
        else:
            print(f"    [SKIP] Studio: {studio} (already exists or error)")

    created_performers = 0
    for performer in sorted(performers):
        result = create_performer(performer)
        if result:
            created_performers += 1
            print(f"    [OK] Performer: {performer}")
        else:
            print(f"    [SKIP] Performer: {performer} (already exists or error)")

    print(f"\n    Created {created_studios} studios, {created_performers} performers")

    # Step 4: Run Auto Tag
    print("\n[4/4] Running Auto Tag...")
    result = run_auto_tag()
    if result.get("data", {}).get("metadataAutoTag"):
        print("    [OK] Auto Tag started!")
    else:
        print("    [FAIL] Auto Tag failed")
        print(f"    Error: {result}")

    print("\n" + "=" * 60)
    print("Done! Check Stash for results.")
    print("=" * 60)

if __name__ == "__main__":
    main()
