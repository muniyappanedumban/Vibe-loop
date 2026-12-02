// Text: docs/legal/PRIVACY_POLICY_R138_SECTION.md (vibeloop1, 18cd386b7). English only (R100). Each part shows only while its feature is on.
import { isOn, usePublicFeatures } from '../lib/publicFeatures';

export function FeaturePrivacy({ features }: { features?: Record<string, unknown> }) {
  const live = usePublicFeatures(); const f = features ?? live;
  const id = isOn(f, 'short_id'), em = isOn(f, 'emergency_info'), tr = isOn(f, 'trust');
  if (!id && !em && !tr) return null;
  return (
    <div data-feature-privacy>
      {id && <><h2>Your VibeLoop ID</h2>
        <p>Every account can have a short 5-character VibeLoop ID so friends can find you. Searching by ID follows your privacy settings: people you have blocked see nothing, and a private account shows only your name and photo. You can ask us to change an ID only if it reads as an offensive word.</p></>}
      {em && <><h2>Emergency info (optional)</h2>
        <p>You may add up to two emergency contacts, your blood group, a short medical note and your city. It is optional, you give consent before saving it, and you can delete it with one tap; deleting your account deletes it too. It is encrypted when stored. We never ask for or keep an identity document for this.</p>
        <p>Our staff can open it only in an emergency such as a risk to life, a missing person, child safety or a medical emergency. Two authorised people must approve, the reason is recorded in a log that cannot be changed, and <strong>we tell you every time it is opened</strong> (who, when and why). We delay that notice only when a written legal order requires it, for at most 30 days. In an emergency, call <strong>112</strong>.</p>
        <p>Requests from police or government reach us through our Grievance Officer and Nodal process under the IT Rules 2021; we do not offer a police button in the app.</p></>}
      {tr && <><h2>Verification documents (optional seals)</h2>
        <p>If you choose to get a seal, you can add documents to your Trust Vault. For Aadhaar we accept only a <strong>masked</strong> Aadhaar (last four digits visible); an unmasked image is refused and deleted at once. You give consent for each check. Document files are deleted 30 days after a decision; a record of your consent (without your identity) is kept for up to 3 years as proof of consent, as Indian law allows. You can withdraw a document at any time.</p></>}
    </div>
  );
}
