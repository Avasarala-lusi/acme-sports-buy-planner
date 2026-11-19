export interface DelayQuestion {
  factory: string;
  days: number;
}

type FactoryName = { factory_id: string; country: string };
type Interpretation = { proposal: DelayQuestion; message?: never } | { proposal?: never; message: string };

const numbers: Record<string, number> = {
  a: 1, an: 1, one: 1, two: 2, three: 3, four: 4, five: 5,
  six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12,
  thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17,
  eighteen: 18, nineteen: 19, twenty: 20,
};

export function interpretDelay(question: string, factories: FactoryName[]): Interpretation {
  const text = question.trim().toLowerCase().replace(/[?.!]$/, "").trim();
  const match = text.match(/^(?:what if\s+)?(?:the\s+)?(.+?)\s+(?:is|runs?|will be)\s+(?:(.+?)\s+late|(?:late|delayed)(?:\s+(?:by|for)(?:\s+(.+))?)?)$/)
    ?? text.match(/^delay\s+(?:production\s+(?:at|in)\s+)?(?:the\s+)?(.+?)\s+by\s+(.+)$/);
  if (!match) {
    return { message: 'Try a production delay question, such as “What if Vietnam is two weeks late?”' };
  }
  const name = match[1].replace(/\s+factory$/, "").trim();
  const matches = factories.filter(f => [f.factory_id, f.factory_id.replace(/^ACME-/i, ""), f.country]
    .some(alias => alias.toLowerCase() === name));
  if (matches.length !== 1) {
    return { message: "Choose one factory using its country or factory ID, for example Vietnam or ACME-VN01." };
  }
  const duration = match[2] ?? match[3];
  if (!duration) return { message: "How long is the delay? Add a number of days or weeks to your question." };
  const amount = duration.match(/^(\d+|[a-z]+)\s+(days?|weeks?)$/);
  if (!amount) return { message: "Enter a whole number of days or weeks, for example 14 days or two weeks." };
  const value = numbers[amount[1]] ?? Number(amount[1]);
  const days = value * (amount[2].startsWith("week") ? 7 : 1);
  if (!Number.isInteger(days) || days < 1 || days > 60) {
    return { message: "Choose a delay between 1 and 60 days." };
  }
  return { proposal: { factory: matches[0].factory_id, days } };
}
