/** Our line icons as a pack of the emoji keyboard (owner 13 Dec). Written in text like a drawn emoji, with the letter i and the number here (lib/mojiText).
 *  A number is in sent messages: add at the END, never move or remove a row. `cp` is the normal emoji an older app shows (the server takes
 *  0x1F300 to 0x1FAFF and 0x2600 to 0x27BF only), written as a number, never as an emoji character. Pure: test/mojiSuggest.test.ts. */
import type { IconName } from '../components/Icon';
export type MojiIcon = { id: number; name: string; category: 'Icons'; icon: IconName; cp: number; words: string };
const ROWS: [IconName, string, number, string][] = [
  ['heart', 'Heart', 0x2764, 'love like pyaar pyar dil प्यार दिल'], ['star', 'Star', 0x1f31f, 'star best favourite sitara tara सितारा तारा'],
  ['flame', 'Fire', 0x1f525, 'fire hot lit trending aag आग'], ['gift', 'Gift', 0x1f381, 'gift present birthday bday tohfa तोहफा जन्मदिन'],
  ['music', 'Music', 0x1f3b5, 'music song gana gaana geet गाना गीत संगीत'], ['camera', 'Camera', 0x1f4f7, 'camera photo pic selfie click tasveer फोटो तस्वीर'],
  ['image', 'Picture', 0x1f5bc, 'picture image gallery wallpaper चित्र'], ['film', 'Film', 0x1f3ac, 'film movie video reel cinema फिल्म सिनेमा वीडियो'],
  ['calendar', 'Calendar', 0x1f4c5, 'date calendar day plan monday tuesday wednesday thursday friday saturday sunday kal tareekh तारीख कल दिन'],
  ['clock', 'Clock', 0x1f552, 'time clock late wait soon minute hour samay der baje समय देर बजे'],
  ['pin', 'Place', 0x1f4cd, 'place location where address kahan jagah pata कहाँ जगह पता'], ['trophy', 'Trophy', 0x1f3c6, 'win won winner trophy champion jeet जीत'],
  ['bolt', 'Lightning', 0x26a1, 'fast quick energy power bijli jaldi बिजली जल्दी'], ['bell', 'Bell', 0x1f514, 'bell remind reminder alert yaad याद घंटी'],
  ['book', 'Book', 0x1f4d6, 'book read study exam padhai kitaab किताब पढ़ाई परीक्षा'], ['shop', 'Shop', 0x1f6cd, 'shop buy shopping order market dukaan खरीद दुकान बाज़ार'],
  ['cash', 'Money', 0x1f4b5, 'money cash pay price rupees paisa paise पैसा पैसे रुपये'], ['wallet', 'Wallet', 0x1f45b, 'wallet purse salary batua बटुआ'],
  ['mic', 'Microphone', 0x1f3a4, 'mic sing voice podcast singer awaaz आवाज़'], ['chart', 'Chart', 0x1f4c8, 'chart growth sales profit results grow'],
  ['bulb', 'Idea', 0x1f4a1, 'idea tip think suggestion vichar विचार सुझाव'], ['flag', 'Flag', 0x1f6a9, 'flag start goal jhanda झंडा'],
  ['lock', 'Lock', 0x1f512, 'lock private secret secure raaz राज़ गुप्त'], ['check', 'Done', 0x2714, 'done yes ok okay confirm finished haan theek हाँ ठीक'],
  ['spark', 'Sparkle', 0x2728, 'new sparkle magic special shine naya नया चमक'], ['compass', 'Travel', 0x1f9ed, 'travel trip tour explore safar yatra सफर यात्रा'],
  ['globe', 'World', 0x1f30d, 'world web website online duniya दुनिया'], ['users', 'Friends', 0x1f465, 'friends team group together collab dost yaar दोस्त यार'],
  ['user', 'Person', 0x1f464, 'me person profile'], ['chat', 'Chat', 0x1f4ac, 'chat talk message call baat बात'], ['home', 'Home', 0x1f3e0, 'home house ghar घर'],
  ['send', 'Send', 0x1f4e8, 'send sent share bhejo भेजो'], ['bookmark', 'Saved', 0x1f516, 'save saved later'], ['eye', 'Look', 0x1f441, 'look see watch dekho देखो'],
  ['link', 'Link', 0x1f517, 'link url'], ['search', 'Search', 0x1f50d, 'search find dhundo ढूंढो'], ['live', 'Live', 0x1f534, 'live stream streaming लाइव'],
  ['palette', 'Art', 0x1f3a8, 'art design draw paint colour color rang रंग'], ['scissors', 'Scissors', 0x2702, 'cut edit trim haircut'], ['smile', 'Smile', 0x1f642, 'smile muskaan मुस्कान'],
];
export const MOJI_ICONS: MojiIcon[] = ROWS.map(([icon, name, cp, words], i) => ({ id: i + 1, name, category: 'Icons', icon, cp, words }));
