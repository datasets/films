"""Tone axes: each is a named group of tags from the MovieLens Tag Genome 2021.

An axis score is the mean of its tags' scores after each tag is standardised across films,
minus the same for any tags listed after "not". The axis is then standardised again.
"""

AXES = {
    # feeling
    "warm": "heartwarming, feel-good, feel good movie, sweet, touching, affectionate, happy ending",
    "humane": "humanity, compassionate, poignant, moving, life philosophy, redemption, morality",
    "bleak": "bleak, grim, depressing, harsh, downbeat, dark",
    "disturbing": "disturbing, brutal, brutality, creepy, sexual abuse, rape, torture",
    "sad": "sad, heartbreaking, tear jerker, melancholy, melancholic, bittersweet, tragedy",
    "tense": "tense, suspense, suspenseful, claustrophobic, paranoia",
    "scary": "scary, frightening, horror, eerie, supernatural",
    "violent": "violent, violence, gory, bloody, gratuitous violence",
    "romantic": "romantic, romance, love story, love, relationships",
    "sentimental": "sentimental, sappy, corny, chick flick, girlie movie",
    # humour
    "funny": "funny, very funny, hilarious, comedy, humorous, humor",
    "silly": "silly, silly fun, goofy, slapstick, farce, absurd, spoof",
    "witty": "witty, clever, good dialogue, great dialogue, dialogue driven, quotable",
    "dark humour": "dark humor, black comedy, dark comedy, satire, satirical, cynical, irreverent",
    "quirky": "quirky, whimsical, off-beat comedy, eccentricity, weird, original",
    # demand on the viewer
    "thoughtful": "thought-provoking, philosophical, philosophy, intellectual, cerebral, reflective, intelligent",
    "meditative": "meditative, slow, slow paced, understated, lyrical, solitude, atmospheric",
    "fast": "fast paced, action packed, chase, good action, fight scenes, exciting",
    "puzzling": "complicated, complicated plot, confusing, twists & turns, plot twist, mindfuck, nonlinear",
    "surreal": "surreal, surrealism, dreamlike, enigmatic, hallucinatory",
    "arthouse": "art house, artsy, criterion, golden palm, foreign, artistic",
    "character-led": "character study, complex characters, intimate, great acting, exceptional acting",
    # look and sound
    "beautiful": "beautifully filmed, cinematography, great cinematography, amazing cinematography, visually stunning, beautiful scenery",
    "stylised": "stylized, stylish, visually appealing, colourful, visual, surreal",
    "spectacle": "special effects, big budget, epic, cgi, explosions",
    "musical": "musical, music, great music, great soundtrack, awesome soundtrack, musicians",
    # subject
    "family life": "family bonds, family, family drama, parenthood, dysfunctional family, father-son relationship",
    "friendship": "friendship, unlikely friendships, buddy movie",
    "growing up": "coming of age, coming-of-age, adolescence, childhood, high school, teenager",
    "for children": "kids, children, kids and family, disney, animated, talking animals",
    "science fiction": "sci-fi, science fiction, scifi, space, future, futuristic",
    "big ideas sci-fi": "intelligent sci-fi, artificial intelligence, time travel, first contact, alternate reality, science",
    "fantasy": "fantasy, magic, fantasy world, fairy tale, mythology",
    "crime": "crime, mafia, gangster, heist, organized crime, detective",
    "mystery": "mystery, murder mystery, investigation, noir, neo-noir",
    "war": "war, wartime, military, wwii, anti-war",
    "political": "political, politics, social commentary, corruption, conspiracy",
    "true story": "true story, based on a true story, biopic, biographical, factual",
    "period": "period piece, costume drama, historical, history, 19th century",
    "faith": "religion, god, catholicism, christianity, destiny",
}

# Films people rate as good or bad. Kept apart from tone: it feeds the quality score, not taste.
GOOD = "masterpiece, great movie, excellent, brilliant, excellent script, good story, storytelling, great acting"
BAD = "bad plot, bad script, bad acting, waste of time, horrible, stupid, lame, boring, pointless, predictable"


def split(tags):
    return [t.strip() for t in tags.split(",")]
