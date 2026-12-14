"""The 22 Viral Post Ideas industries, their keyword classifiers, and fill searches."""
import re

# key, label, emoji, blurb, keyword regex (matched on lowercased text), Hacker News fill queries
IND = [
 ("ai-tech", "AI & Tech", "🤖", "AI launches, breakout open-source repos, and the tech stories the internet can't stop arguing about.",
  r"\b(ai|a\.i\.|artificial intelligence|openai|chatgpt|gpt-?\d|claude|anthropic|gemini|llm|llms|deepseek|nvidia|apple|iphone|ipad|google|microsoft|meta|android|chip|chips|semiconductor|robot|robots|robotics|software|app|startup ai|machine learning|neural|agent|agents|copilot|cursor|grok|xai|data ?center|datacent|quantum|linux|open.source|github|programming|developer|developers|coding|smartphone|samsung|pixel|tech|laptop|gpu|cloud|aws|browser|firefox|chrome|rust|python|javascript|compiler|kernel)\b",
  ["AI", "OpenAI", "Nvidia"]),
 ("business-startups", "Business & Startups", "🚀", "Funding rounds, founder drama, IPO filings, layoffs, and companies making bold moves.",
  r"\b(startup|startups|founder|founders|ceo|ipo|acquisition|acquire|acquires|merger|layoff|layoffs|funding|raises|valuation|unicorn|venture|vc|y combinator|company|companies|corporate|business|brand|bankrupt|bankruptcy|chapter 11|revenue|profit|earnings|antitrust|walmart|amazon|tesla|boeing|disney|starbucks|mcdonald|costco|target|nike|shareholders|board)\b",
  ["startup", "IPO", "acquisition", "CEO", "founder", "funding"]),
 ("investing-markets", "Investing & Markets", "📈", "Market-moving news, big stock swings, rate moves, and the numbers traders are watching.",
  r"\b(stock|stocks|shares|market|markets|wall street|nasdaq|dow|s&p|s&p 500|fed|federal reserve|rate cut|rate hike|interest rates?|treasury|treasuries|bond|bonds|yield|yields|investor|investors|investing|hedge fund|etf|earnings|stock trading|day trading|traders|selloff|sell-off|bull|bear market|gold|oil price|berkshire|buffett|robinhood|ticker)\b",
  ["stocks", "Federal Reserve", "Wall Street", "investors"]),
 ("crypto-web3", "Crypto & Web3", "🪙", "Biggest coin moves, trending tokens, and the crypto stories blowing up today.",
  r"\b(crypto|cryptocurrency|bitcoin|btc|ethereum|eth|solana|xrp|dogecoin|doge|memecoin|meme coin|stablecoin|stablecoins|token|tokens|blockchain|web3|defi|nft|nfts|coinbase|binance|altcoin|satoshi|wallet|mining)\b",
  ["bitcoin", "crypto", "ethereum"]),
 ("real-estate-housing", "Real Estate & Housing", "🏠", "Mortgage rates, home prices, rent, and the housing fights everyone has an opinion on.",
  r"\b(housing|home prices?|homes|house prices?|mortgage|mortgages|rent|rents|renters|landlord|landlords|tenant|tenants|real estate|realtor|zillow|redfin|homebuyers?|homeowners?|apartment|apartments|condo|condos|property tax|property values|eviction|evictions|hud|zoning|construction)\b",
  ["housing", "mortgage", "rent", "home prices", "landlord", "real estate"]),
 ("personal-finance-economy", "Personal Finance & Economy", "💵", "Jobs, inflation, prices, taxes, debt, and the economy stories hitting people's wallets.",
  r"\b(inflation|economy|economic|recession|jobs report|unemployment|wages|salary|salaries|paycheck|prices|price|cost of living|tariff|tariffs|taxes|tax|irs|social security|medicare|debt|credit card|credit score|savings|retirement|401\(k\)|budget|gdp|consumer|cpi|grocery prices|gas prices|stimulus|student loans?|minimum wage|bls|national debt)\b",
  ["inflation", "economy", "tariffs", "prices", "taxes"]),
 ("health-longevity", "Health & Longevity", "🧬", "Medical breakthroughs, drug news, outbreaks, and the health claims worth a second look.",
  r"\b(health|healthy|disease|diseases|cancer|alzheimer|alzheimer's|dementia|vaccine|vaccines|virus|flu|covid|measles|outbreak|drug|drugs|fda|ozempic|wegovy|glp-1|obesity|diet|sleep|longevity|aging|heart|brain|doctor|doctors|hospital|hospitals|patients?|medical|medicine|study finds|mental health|cdc|rfk|surgery|pharma|pfizer|nutrition|fitness)\b",
  ["cancer", "health", "FDA", "disease", "vaccine"]),
 ("consumer-products-recalls", "Consumer Products & Recalls", "⚠️", "Recalls on everyday products, safety warnings, and stuff people need to check at home today.",
  r"\b(recall|recalls|recalled|cpsc|salmonella|listeria|e\. coli|choking|fire hazard|burn hazard|injury hazard|contamination|undeclared|allergen|product safety|safety warning|warning issued)\b",
  ["recall"]),
 ("cybersecurity-privacy", "Cybersecurity & Privacy", "🔐", "Hacks, breaches, exploited flaws, surveillance, and privacy fights happening right now.",
  r"\b(hack|hacked|hacker|hackers|hacking|breach|breaches|data breach|ransomware|malware|phishing|scam|scams|vulnerability|vulnerabilities|exploit|exploited|zero-day|cve|cisa|privacy|surveillance|spyware|encryption|password|passwords|cyber|cyberattack|cybersecurity|security flaw|leak|leaked|nsa|tracking|backdoor|ddos)\b",
  ["breach", "ransomware", "privacy"]),
 ("legal-policy", "Legal & Policy", "⚖️", "Court rulings, lawsuits, new laws, executive orders, and the policy fights driving the conversation.",
  r"\b(court|supreme court|judge|judges|lawsuit|lawsuits|sued|sues|ruling|ruled|verdict|trial|jury|attorney|lawyer|lawyers|law|laws|legal|doj|justice department|congress|senate|house vote|bill|legislation|executive order|regulation|regulators|ftc|sec charges|ban|banned|indicted|indictment|charged|arrested|trump|white house|governor|election|policy|ice (?:agents|detention|raids?|arrests?)|immigration|aba|epstein|pardon)\b",
  ["lawsuit", "court ruling", "Supreme Court"]),
 ("sports-athletics", "Sports & Athletics", "🏆", "Breakout performances, trades, upsets, and the games and athletes everyone is searching.",
  r"\b(nfl|nba|nhl|mlb|mls|wnba|ncaa|fifa|uefa|ufc|wwe|nascar|f1|formula 1|grand prix|super bowl|world cup|olympics?|playoffs?|quarterback|touchdown|coach|football|basketball|baseball|hockey|soccer|tennis|golf|boxing|wrestling|athlete|athletes|player|players|footballer|team|league|season|draft|trade|traded|heisman|championship|tournament|stadium|vs\.?|premier league|liga|serie a|bundesliga|champions league|chiefs|eagles|cowboys|packers|49ers|steelers|patriots|ravens|bills|bengals|lions|bears|vikings|dolphins|broncos|raiders|chargers|rams|seahawks|buccaneers|commanders|texans|colts|jaguars|titans|browns|falcons|saints|panthers|lakers|celtics|warriors|knicks|nets|bulls|cavaliers|mavericks|nuggets|pistons|rockets|pacers|clippers|grizzlies|bucks|timberwolves|pelicans|76ers|sixers|suns|spurs|raptors|wizards|yankees|dodgers|red sox|mets|cubs|astros|braves|phillies|padres|mariners|orioles|blue jays|red wings|bruins|maple leafs|canadiens|penguins|blackhawks|oilers|flyers|capitals|avalanche|devils|islanders|hischier|ohtani|lebron|mahomes|messi|ronaldo)\b",
  ["NFL", "NBA", "soccer"]),
 ("entertainment-pop-culture", "Entertainment & Pop Culture", "🎬", "Celebrities, movies, music, TV, and the pop-culture moments taking over feeds.",
  r"\b(movie|movies|film|films|box office|trailer|actor|actress|singer|rapper|band|album|song|songs|music|concert|tour|grammy|grammys|oscar|oscars|emmy|golden globes?|netflix|disney\+?|hbo|hulu|streaming|tv series|television|sitcom|reality tv|celebrity|celebrities|kardashian|kardashians|jenner|taylor swift|beyonce|drake|chalamet|marvel|star wars|dune|anime|wheel of fortune|jeopardy|snl|host|comedian|kpop|k-pop|bts|wedding|engaged|divorce|dating)\b",
  ["movie", "Netflix", "album"]),
 ("gaming-esports", "Gaming & Esports", "🎮", "Game launches, top sellers, console news, and the esports stories gamers are sharing.",
  r"\b(game|games|gaming|gamer|gamers|video game|video games|esports|steam|playstation|ps5|ps6|xbox|nintendo|switch 2|valve|twitch|fortnite|minecraft|roblox|gta|gta 6|call of duty|zelda|pokemon|pokémon|elden ring|epic games|ubisoft|ea sports|riot|league of legends|speedrun|console|indie game|steam deck|steam machine)\b",
  ["video game", "Steam", "Nintendo"]),
 ("autos-evs", "Autos & EVs", "🚗", "EV launches, car recalls, self-driving news, and the auto stories drivers care about.",
  r"\b(car|cars|ev|evs|electric vehicle|electric vehicles|tesla|cybertruck|waymo|robotaxi|self-driving|autonomous|autopilot|ford|gm|general motors|toyota|honda|hyundai|kia|rivian|lucid|byd|stellantis|jeep|chevrolet|chevy|bmw|mercedes|porsche|ferrari|nhtsa|vehicle|vehicles|truck|trucks|driver|drivers|dealership|charging|battery|uber|lyft|motorcycle|traffic)\b",
  ["Tesla", "electric vehicle", "self-driving"]),
 ("travel-aviation", "Travel & Aviation", "✈️", "Flight chaos, airline news, airport delays, and the travel stories everyone with a trip planned needs.",
  r"\b(airline|airlines|airport|airports|flight|flights|faa|tsa|boeing 737|airbus|pilot|pilots|passenger|passengers|delta|united airlines|american airlines|southwest|jetblue|spirit airlines|ground stop|delays?|cruise|travel|travelers|tourism|tourist|hotel|hotels|airbnb|vacation|passport|visa|amtrak|train|holiday travel)\b",
  ["airline", "airport", "flight", "travel", "TSA", "FAA", "hotel"]),
 ("food-restaurants", "Food & Restaurants", "🍔", "Food recalls, restaurant chains, menu drama, and what people are eating and arguing about.",
  r"\b(food|foods|restaurant|restaurants|chef|chefs|menu|fast food|mcdonald's|mcdonalds|starbucks|chipotle|taco bell|wendy's|burger|pizza|coffee|grocery|groceries|recipe|eat|eating|snack|snacks|candy|chocolate|beer|wine|drink|drinks|ultraprocessed|ultra-processed|dining|bakery|meal|meals|peanut|eggs|beef|chicken|milk)\b",
  ["restaurant", "food", "fast food", "grocery", "coffee"]),
 ("energy-climate", "Energy & Climate", "⚡", "Extreme weather, earthquakes, energy prices, climate data, and the planet stories with real stakes.",
  r"\b(climate|weather|storm|storms|hurricane|tornado|blizzard|snow|winter storm|flood|flooding|wildfire|wildfires|heat wave|earthquake|tsunami|volcano|drought|emissions|carbon|fossil fuel|oil|gas|natural gas|solar|wind power|nuclear|power grid|blackout|outage|energy|electricity|utility|amoc|arctic|glacier|noaa|el nino|la nina)\b",
  ["climate", "energy", "power grid"]),
 ("space-science", "Space & Science", "🔭", "Launches, discoveries, wild research results, and the science stories that make people say 'wait, what?'",
  r"\b(space|spacex|starship|falcon 9|nasa|rocket|rockets|launch|launches|satellite|satellites|orbit|moon|lunar|mars|artemis|asteroid|comet|telescope|jwst|webb|galaxy|planet|planets|astronaut|astronauts|esa|blue origin|science|scientists|researchers|physics|dinosaur|fossil|species|discovery|discovered|study|biology|evolution|ocean|archaeolog|ancient)\b",
  ["NASA", "SpaceX", "scientists"]),
 ("careers-recruiting", "Careers & Recruiting", "💼", "Layoffs, hiring, remote work fights, pay, and the workplace stories people forward to their group chat.",
  r"\b(job|jobs|hiring|hire|hires|layoff|layoffs|laid off|fired|firing|employee|employees|employer|employers|workers|worker|workforce|remote work|return to office|rto|work from home|salary|salaries|pay|recruiter|recruiters|recruiting|resume|interview|career|careers|union|unions|labor strike|workers strike|labor|four-day week|h-1b|unemployment|job market|linkedin|boss|workplace|burnout)\b",
  ["layoffs", "hiring", "remote work", "jobs", "workers"]),
 ("education-higher-ed", "Education & Higher Ed", "🎓", "Colleges, schools, student debt, admissions, and the education debates heating up.",
  r"\b(school|schools|student|students|teacher|teachers|college|colleges|university|universities|campus|education|department of education|harvard|yale|stanford|mit|princeton|columbia|admissions|tuition|student loan|student loans|graduates|graduation|degree|degrees|law school|law schools|aba|accreditation|k-12|classroom|homeschool|sat|act test|professor|professors|phd)\b",
  ["university", "students", "school", "college", "teachers"]),
 ("ecommerce-retail", "E-Commerce & Retail", "🛒", "Top shopping apps, retail shakeups, holiday deals, and what shoppers are buying and returning.",
  r"\b(shopping|shoppers|retail|retailer|retailers|store|stores|amazon|walmart|target|costco|shein|temu|tiktok shop|ebay|etsy|shopify|black friday|cyber monday|holiday shopping|holiday deals|discount|discounts|product returns|package delivery|amazon prime|e-commerce|ecommerce|online shopping|mall|malls|checkout|retail sales|store closures?|gift guide|toy|toys)\b",
  ["retail", "Amazon", "shopping", "Walmart", "Shopify"]),
 ("media-creator-economy", "Media & Creator Economy", "📣", "Top podcasts, creator drama, platform changes, and the media stories shaping who gets attention.",
  r"\b(youtube|youtuber|tiktok|instagram|facebook|x\.com|twitter|bluesky|threads|reddit|substack|podcast|podcasts|podcaster|creator|creators|influencer|influencers|streamer|mrbeast|newsletter|journalism|journalist|journalists|newspaper|news anchor|media|social media|viral|meme|memes|algorithm|followers|subscribers|cnn|fox news|new york times|washington post|bbc|npr|spotify|kodak)\b",
  ["YouTube", "TikTok", "podcast"]),
]

KEYS = [i[0] for i in IND]
LABEL = {i[0]: i[1] for i in IND}
RX = {i[0]: re.compile(i[4], re.I) for i in IND}
FILL = {i[0]: i[5] for i in IND}

# Old 10-sector URLs from the first version, redirected to their new industry pages.
OLD = {"tech": "ai-tech", "business": "business-startups", "finance": "investing-markets", "realestate": "real-estate-housing",
       "legal": "legal-policy", "marketing": "media-creator-economy", "ecommerce": "ecommerce-retail", "cyber": "cybersecurity-privacy",
       "health": "health-longevity", "culture": "entertainment-pop-culture"}


MEMORY_RECALL = re.compile(r"\b(?:doesn'?t|does not|didn'?t|did not|can'?t|cannot|couldn'?t|don'?t)\s+recall\b|"
                          r"\brecalls\s+(?:her|his|their|my|our|its\s+own|the\s+(?:moment|day|night|time|first|last)|when|how|why|being|growing|filming|meeting|working|making|seeing|getting|living|playing)\b|"
                          r"\b(?:star|actor|actress|singer|host|player|coach|anchor|author|survivor|witness|mom|dad|mother|father)\s+recalls\b|"
                          r"\brecalls\b(?![^.]*\b(?:due to|because|risk|hazards?|injur\w*|voluntar\w*|safety|contamination|defect\w*|million|units)\b)(?!\s+(?:about|certain|more|over|nearly|around|up\s+to|[\d.,]+|all|its)\b)", re.I)


def hits(text):
    t = (text or "").lower()
    t = MEMORY_RECALL.sub(" ", t)   # "Mary Cosby recalls heartbreaking moment", "doesn't recall": memory, not a product recall
    out = {}
    for k in KEYS:
        n = len(set(m.group(0) for m in RX[k].finditer(t)))
        if n:
            out[k] = n
    return out


PRIMARY_RULES = [
    (re.compile(r"army.{0,3}navy|\b(nfl|nba|nhl|mlb|mls|ncaa|wnba|ufc|wwe|pga|fifa|super bowl|world series|stanley cup|march madness|premier league|champions league|touchdowns?|quarterbacks?)\b", re.I), "sports-athletics"),
    (re.compile(r"\b(blasts?(?! off)|explosions?|bombings?|air ?strikes?|missiles?|drug war|war on drugs|drug trafficking|cartels?|narco\w*|gunmen|hostages?|terror\w*|massacre|coup|invasion|ceasefire|shelling|insurgen\w*)\b", re.I), "legal-policy"),
]


def classify(topic, ctx="", hint=None, weak=""):
    """Rank industries for a story: words in the topic count double, then supporting context, then the source's natural home.
    Weak context (e.g. the headlines behind a search spike) is only used when nothing else matches.
    Returns [(industry, score), ...] best first."""
    forced = next((k for rx, k in PRIMARY_RULES if rx.search(topic or "")), None)
    sc = {}
    for k, n in hits(topic).items():
        sc[k] = sc.get(k, 0) + 2 * n
    for k, n in hits(ctx).items():
        sc[k] = sc.get(k, 0) + n
    if not sc and weak:
        sc = hits(weak)
    if hint:
        for h in ([hint] if isinstance(hint, str) else hint):
            sc[h] = sc.get(h, 0) + (4 if h in ("sports-athletics", "gaming-esports") else 1.5)
    if forced:
        sc[forced] = max(sc.values(), default=0) + 50   # Dec 14 2026: keyword rule wins, so Army-Navy is Sports and conflict/crime news is Legal & Policy
    return sorted(sc.items(), key=lambda kv: (-kv[1], KEYS.index(kv[0])))
