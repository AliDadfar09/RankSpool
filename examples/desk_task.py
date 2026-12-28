"""Fictional support tickets. Route by the requested remedy, not past events."""

import random
from itertools import product

ACTIONS = ("billing", "delivery", "returns")
INSTRUCTION = "Classify this help request. Answer billing, delivery or returns."

ITEMS = {
    "train": "lamp kettle jacket speaker backpack charger".split(),
    "valid": ["tripod", "watch"],
    "test": ("mug hoodie headset camera keyboard pillow rug suitcase "
             "sweater blender wallet monitor helmet mouse blanket umbrella").split(),
}

TEMPLATES = {
    "train": {
        "billing": [
            "My card was charged twice for the {}.",
            "I need a tax invoice for my {}.",
            "My discount code didn't reduce the price of the {}.",
            "Why did the payment for the {} fail?",
            "The {} arrived but the amount on my statement is wrong.",
            "Can I pay for the {} with a different card?",
            "I can't download the receipt for the {}.",
            "Please explain the extra fee on my {} order.",
        ],
        "delivery": [
            "Where is my {}? It was due yesterday.",
            "Can you track the parcel with my {}?",
            "Please change the shipping address for my {}.",
            "I missed the driver bringing the {}. Can they try again?",
            "I paid for the {} last week. When will it arrive?",
            "The courier left the {} at the wrong house.",
            "Has my {} been dispatched yet?",
            "The tracking link for my {} stopped working.",
        ],
        "returns": [
            "How do I send my {} back?",
            "Can I exchange the {} for another color?",
            "The {} arrived damaged. I'd like a replacement.",
            "I bought the wrong {}. Where can I drop it off for a refund?",
            "Can I swap my {} if I lost the receipt?",
            "Please send a prepaid label so I can ship the {} back.",
            "My {} arrived today. How long do I have to change my mind?",
            "I no longer need my {}. Will you take it back?",
        ],
    },
    "valid": {
        "billing": [
            "The total jumped at checkout for this {}. Why?",
            "Could I get proof of purchase for the {}?",
            "The {} was on sale but I paid full price.",
        ],
        "delivery": [
            "How soon can the courier bring my {}?",
            "The parcel with the {} has been at the depot for days.",
            "Could you redirect my {} to my office?",
        ],
        "returns": [
            "Will you accept my {} back without the box?",
            "My {} broke on day one. Can you replace it?",
            "Is it too late to trade my {} for a different model?",
        ],
    },
    "test": {
        "billing": [
            "The {} came on time. Why are there two identical debits?",
            "My company needs its name added to the invoice for the {}.",
            "I chose free shipping for the {}. Please reverse the courier fee.",
            "Can I split the cost of the {} across two cards?",
            "Checkout keeps declining my card when I try to buy the {}.",
            "I paid cash for my {}. Can you email me a receipt?",
            "The {} costs 80 but I was charged 95. Can you check?",
            "The voucher worked on screen, but my bank shows full price for the {}.",
            "I kept the {}. Why is there still a hold on my card?",
            "Can you show the tax separately on the receipt for my {}?",
            "My bank approved the {} purchase but your site says unpaid.",
            "I was promised a price match on the {}. Can you adjust the total?",
            "Why was the {} charged in dollars instead of dirhams?",
            "I ordered one {}. The invoice lists two. Please correct it.",
            "The courier already collected cash for the {}. Why do I still owe money?",
            "My store credit wasn't applied to the {}. Please fix the balance.",
        ],
        "delivery": [
            "My card went through. Why hasn't the {} left your warehouse?",
            "The {} shows as delivered but the doorstep is empty.",
            "I put the wrong flat number on the {} order. Can you update the driver?",
            "Will my {} get here before I leave on Friday?",
            "The driver couldn't reach me. Can they bring the {} tomorrow?",
            "The replacement {} is already in transit. Where is it now?",
            "Can you hold my {} at the depot for pickup?",
            "The parcel scan for my {} hasn't changed since Monday. Is it lost?",
            "The tracking page for my {} says address unknown. Who do I contact?",
            "Please ask the courier to leave my {} with reception.",
            "The photo shows my {} outside someone else's door. Can you find it?",
            "Which carrier has my {} and what's the tracking number?",
            "Can my {} go to a locker instead of my home?",
            "I paid extra for express. Can you tell me when my {} will reach me?",
            "The box with my {} is stuck in transit. Please trace it.",
            "I got a receipt but no shipping notice. Is my {} on its way?",
        ],
        "returns": [
            "The courier was on time but the {} is cracked. Can I swap it?",
            "I have the invoice. Can I bring the {} back to a store?",
            "I opened the packaging. Is my {} still eligible for an exchange?",
            "I was given the same {} twice. Can I send the spare back?",
            "You sent the wrong model. Please replace my {} with the one I chose.",
            "Can I get store credit if I give back my {}?",
            "I want to ship my unwanted {} back. Who pays for postage?",
            "The {} was a gift. Can I trade it in without proof of purchase?",
            "The {} looks different from the photos. How do I get a refund for it?",
            "I changed my mind about the {} after it arrived. Can I mail it back?",
            "Do I need the original box to exchange my {}?",
            "Please arrange collection of the defective {} for a replacement.",
            "Can I swap the {} I received for a cheaper version?",
            "My {} is still sealed. How many days do I have to give it back?",
            "I paid by card. Can I hand the {} back for a refund in person?",
            "The {} isn't suitable. Where do I get a label to send it back?",
        ],
    },
}


def cases(split):
    """Interleave balanced triples. Each test phrase appears exactly once."""
    if split not in TEMPLATES:
        raise ValueError("split must be train, valid or test")
    rng = random.Random("desk:" + split)
    groups = []
    for label in ACTIONS:
        items = ITEMS[split].copy()
        rng.shuffle(items)
        phrases = TEMPLATES[split][label]
        pairs = zip(phrases, items, strict=True) if split == "test" else product(phrases, items)
        rows = [(phrase.format(item), label) for phrase, item in pairs]
        rng.shuffle(rows)
        groups.append(rows)
    return [row for triple in zip(*groups, strict=True) for row in rng.sample(triple, 3)]
