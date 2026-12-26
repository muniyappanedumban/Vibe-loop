// The names in the sky, in the person's language: the world's name and the Indian one (`own`). The names of single stars are the same everywhere and stay in starData.ts.
import { t as $t } from '../lib/config';

const K = 'app.engines.starWords.';
export function bodyName(id: string, own: boolean): string { switch (id) {
  case 'sun': return own ? $t(K + 'own_sun', 'Surya') : $t(K + 'p_sun', 'Sun'); case 'moon': return own ? $t(K + 'own_moon', 'Chandra') : $t(K + 'p_moon', 'Moon');
  case 'mercury': return own ? $t(K + 'own_mercury', 'Budha') : $t(K + 'p_mercury', 'Mercury'); case 'venus': return own ? $t(K + 'own_venus', 'Shukra') : $t(K + 'p_venus', 'Venus');
  case 'mars': return own ? $t(K + 'own_mars', 'Mangala') : $t(K + 'p_mars', 'Mars'); case 'jupiter': return own ? $t(K + 'own_jupiter', 'Guru') : $t(K + 'p_jupiter', 'Jupiter');
  case 'saturn': return own ? $t(K + 'own_saturn', 'Shani') : $t(K + 'p_saturn', 'Saturn');
  default: return ''; } }
export function figureName(id: string, own: boolean): string { switch (id) {
  case 'Ori': return own ? $t(K + 'own_Ori', 'Kalapurusha') : $t(K + 'f_Ori', 'Orion'); case 'Tau': return own ? $t(K + 'own_Tau', 'Vrishabha') : $t(K + 'f_Tau', 'Bull');
  case 'Gem': return own ? $t(K + 'own_Gem', 'Mithuna') : $t(K + 'f_Gem', 'Twins'); case 'Aur': return own ? $t(K + 'own_Aur', 'Sarathi') : $t(K + 'f_Aur', 'Charioteer');
  case 'CMa': return own ? $t(K + 'own_CMa', 'Brihat Lubdhaka') : $t(K + 'f_CMa', 'Great Dog'); case 'CMi': return own ? $t(K + 'own_CMi', 'Laghu Lubdhaka') : $t(K + 'f_CMi', 'Little Dog');
  case 'Leo': return own ? $t(K + 'own_Leo', 'Simha') : $t(K + 'f_Leo', 'Lion'); case 'Vir': return own ? $t(K + 'own_Vir', 'Kanya') : $t(K + 'f_Vir', 'Maiden');
  case 'Boo': return own ? $t(K + 'own_Boo', 'Bhutapa') : $t(K + 'f_Boo', 'Herdsman'); case 'CrB': return own ? $t(K + 'own_CrB', 'Uttara Mukuta') : $t(K + 'f_CrB', 'Northern Crown');
  case 'Sco': return own ? $t(K + 'own_Sco', 'Vrishchika') : $t(K + 'f_Sco', 'Scorpion'); case 'Sgr': return own ? $t(K + 'own_Sgr', 'Dhanu') : $t(K + 'f_Sgr', 'Archer');
  case 'Lib': return own ? $t(K + 'own_Lib', 'Tula') : $t(K + 'f_Lib', 'Scales'); case 'Aql': return own ? $t(K + 'own_Aql', 'Garuda') : $t(K + 'f_Aql', 'Eagle');
  case 'Cyg': return own ? $t(K + 'own_Cyg', 'Hamsa') : $t(K + 'f_Cyg', 'Swan'); case 'Lyr': return own ? $t(K + 'own_Lyr', 'Veena') : $t(K + 'f_Lyr', 'Lyre');
  case 'Peg': return own ? $t(K + 'own_Peg', 'Mahashva') : $t(K + 'f_Peg', 'Winged Horse'); case 'And': return own ? $t(K + 'own_And', 'Devayani') : $t(K + 'f_And', 'Andromeda');
  case 'Cas': return own ? $t(K + 'own_Cas', 'Sharmishtha') : $t(K + 'f_Cas', 'Cassiopeia'); case 'Per': return own ? $t(K + 'own_Per', 'Yayati') : $t(K + 'f_Per', 'Perseus');
  case 'UMa': return own ? $t(K + 'own_UMa', 'Saptarishi') : $t(K + 'f_UMa', 'Great Bear'); case 'UMi': return own ? $t(K + 'own_UMi', 'Laghu Saptarishi') : $t(K + 'f_UMi', 'Little Bear');
  case 'Cru': return own ? $t(K + 'own_Cru', 'Trishanku') : $t(K + 'f_Cru', 'Southern Cross'); case 'Cen': return own ? $t(K + 'own_Cen', 'Narashva') : $t(K + 'f_Cen', 'Centaur');
  case 'Crv': return own ? $t(K + 'own_Crv', 'Hasta') : $t(K + 'f_Crv', 'Crow'); case 'Ari': return own ? $t(K + 'own_Ari', 'Mesha') : $t(K + 'f_Ari', 'Ram');
  case 'Cap': return own ? $t(K + 'own_Cap', 'Makara') : $t(K + 'f_Cap', 'Sea Goat'); case 'Aqr': return own ? $t(K + 'own_Aqr', 'Kumbha') : $t(K + 'f_Aqr', 'Water Bearer');
  case 'Psc': return own ? $t(K + 'own_Psc', 'Meena') : $t(K + 'f_Psc', 'Fishes'); case 'Cnc': return own ? $t(K + 'own_Cnc', 'Karka') : $t(K + 'f_Cnc', 'Crab');
  case 'Hya': return own ? $t(K + 'own_Hya', 'Vasuki') : $t(K + 'f_Hya', 'Water Snake'); case 'Del': return own ? $t(K + 'own_Del', 'Dhanishta') : $t(K + 'f_Del', 'Dolphin');
  case 'Dra': return own ? $t(K + 'own_Dra', 'Kaliya') : $t(K + 'f_Dra', 'Dragon'); case 'Her': return own ? $t(K + 'own_Her', 'Shauri') : $t(K + 'f_Her', 'Hercules');
  case 'Oph': return own ? $t(K + 'own_Oph', 'Bhujangadhara') : $t(K + 'f_Oph', 'Serpent Bearer'); case 'Lep': return own ? $t(K + 'own_Lep', 'Shasha') : $t(K + 'f_Lep', 'Hare');
  case 'Cep': return own ? $t(K + 'own_Cep', 'Vrishaparva') : $t(K + 'f_Cep', 'Cepheus'); case 'Vel': return own ? $t(K + 'own_Vel', 'Naukapata') : $t(K + 'f_Vel', 'Sails');
  case 'Car': return own ? $t(K + 'own_Car', 'Nauka') : $t(K + 'f_Car', 'Keel'); case 'Gru': return own ? $t(K + 'own_Gru', 'Baka') : $t(K + 'f_Gru', 'Crane');
  case 'PsA': return own ? $t(K + 'own_PsA', 'Dakshina Matsya') : $t(K + 'f_PsA', 'Southern Fish'); case 'Cet': return own ? $t(K + 'own_Cet', 'Timingila') : $t(K + 'f_Cet', 'Whale');
  case 'Tri': return own ? $t(K + 'own_Tri', 'Trikona') : $t(K + 'f_Tri', 'Triangle'); case 'Eri': return own ? $t(K + 'own_Eri', 'Vaitarani') : $t(K + 'f_Eri', 'River');
  case 'Pup': return own ? $t(K + 'own_Pup', 'Naukaprishtha') : $t(K + 'f_Pup', 'Stern');
  default: return ''; } }
/** The 27 nakshatras, 0 = Ashwini. */
export const nakName = (i: number): string => [
  $t(K + 'n1', 'Ashwini'), $t(K + 'n2', 'Bharani'), $t(K + 'n3', 'Krittika'), $t(K + 'n4', 'Rohini'), $t(K + 'n5', 'Mrigashira'),
  $t(K + 'n6', 'Ardra'), $t(K + 'n7', 'Punarvasu'), $t(K + 'n8', 'Pushya'), $t(K + 'n9', 'Ashlesha'), $t(K + 'n10', 'Magha'),
  $t(K + 'n11', 'Purva Phalguni'), $t(K + 'n12', 'Uttara Phalguni'), $t(K + 'n13', 'Hasta'), $t(K + 'n14', 'Chitra'), $t(K + 'n15', 'Swati'),
  $t(K + 'n16', 'Vishakha'), $t(K + 'n17', 'Anuradha'), $t(K + 'n18', 'Jyeshtha'), $t(K + 'n19', 'Mula'), $t(K + 'n20', 'Purva Ashadha'),
  $t(K + 'n21', 'Uttara Ashadha'), $t(K + 'n22', 'Shravana'), $t(K + 'n23', 'Dhanishta'), $t(K + 'n24', 'Shatabhisha'), $t(K + 'n25', 'Purva Bhadrapada'),
  $t(K + 'n26', 'Uttara Bhadrapada'), $t(K + 'n27', 'Revati'),
][i] ?? '';
export const showerName = (id: string): string => (({ quadrantids: $t(K + 's_quadrantids', 'Quadrantids'), lyrids: $t(K + 's_lyrids', 'Lyrids'), eta_aquariids: $t(K + 's_eta_aquariids', 'Eta Aquariids'), perseids: $t(K + 's_perseids', 'Perseids'), orionids: $t(K + 's_orionids', 'Orionids'), leonids: $t(K + 's_leonids', 'Leonids'), geminids: $t(K + 's_geminids', 'Geminids') }) as Record<string, string>)[id] ?? '';
/** Eight sides of the sky. */
export const sideName = (dir: number): string => [$t(K + 'd_n', 'North'), $t(K + 'd_ne', 'North-east'), $t(K + 'd_e', 'East'), $t(K + 'd_se', 'South-east'), $t(K + 'd_s', 'South'), $t(K + 'd_sw', 'South-west'), $t(K + 'd_w', 'West'), $t(K + 'd_nw', 'North-west')][Math.round((((dir % 360) + 360) % 360) / 45) % 8];
