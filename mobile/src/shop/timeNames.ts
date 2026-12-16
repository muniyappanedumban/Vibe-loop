// The words beside the three times of a shop order (shop_order_times.py), the same for the buyer, the delivery person and the store.
import { t as $t } from '../lib/config';
export const timeNames = (collect = false) => ({ ready: $t('app.shop.time_ready', 'Ready'), ...(collect ? {} : { picked: $t('app.shop.time_picked', 'Picked up'), arrive: $t('app.shop.time_arrive', 'Arrives') }) });
