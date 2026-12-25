package app.loopvib.play

import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingClient.BillingResponseCode as Code
import com.android.billingclient.api.BillingClientStateListener
import com.android.billingclient.api.BillingFlowParams
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.PendingPurchasesParams
import com.android.billingclient.api.ProductDetails
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener
import com.android.billingclient.api.QueryProductDetailsParams
import com.android.billingclient.api.QueryPurchasesParams
import expo.modules.kotlin.Promise
import expo.modules.kotlin.functions.Queues
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition

/**
 * Google Play's own payment page for plans. This side only opens it and hands over what Google gave: the LoopVib server asks Google about every purchase and
 * confirms it there (play_billing.py), so nothing is unlocked or confirmed on the phone.
 */
class LoopvibPlayModule : Module() {
  private var client: BillingClient? = null
  private var buying: Promise? = null
  private val details = HashMap<String, ProductDetails>()

  private val bought = PurchasesUpdatedListener { r, list ->
    val p = buying; buying = null
    when (r.responseCode) {
      Code.OK -> p?.resolve(mapOf("state" to "bought", "purchases" to (list ?: emptyList()).map(::plain)))
      Code.USER_CANCELED -> p?.resolve(mapOf("state" to "cancelled", "purchases" to emptyList<Any>()))
      Code.ITEM_ALREADY_OWNED -> p?.resolve(mapOf("state" to "owned", "purchases" to emptyList<Any>()))
      else -> p?.reject("PLAY_${r.responseCode}", "Google Play didn't finish the payment", null)
    }
  }

  private fun plain(p: Purchase) = mapOf("token" to p.purchaseToken, "products" to p.products, "waiting" to (p.purchaseState == Purchase.PurchaseState.PENDING))

  /** Runs `then` with a connected client, or says why there is none. */
  private fun ready(promise: Promise, then: (BillingClient) -> Unit) {
    val ctx = appContext.reactContext ?: return promise.reject("PLAY_NONE", "Google Play isn't available", null)
    val c = client ?: BillingClient.newBuilder(ctx).setListener(bought)
      .enablePendingPurchases(PendingPurchasesParams.newBuilder().enableOneTimeProducts().build())
      .enableAutoServiceReconnection().build().also { client = it }
    if (c.isReady) return then(c)
    var said = false      // Google may call more than once: the promise is answered once
    c.startConnection(object : BillingClientStateListener {
      override fun onBillingSetupFinished(r: BillingResult) {
        if (said) return
        said = true
        if (r.responseCode == Code.OK) then(c) else promise.reject("PLAY_${r.responseCode}", "Google Play isn't available on this phone", null)
      }
      override fun onBillingServiceDisconnected() {}
    })
  }

  override fun definition() = ModuleDefinition {
    Name("LoopvibPlay")

    /** The price of each base plan, in Google's own words. A free first time or an offer isn't used: the plain base plan only. */
    AsyncFunction("products") { ids: List<String>, promise: Promise ->
      ready(promise) { c ->
        val ask = ids.distinct().map { QueryProductDetailsParams.Product.newBuilder().setProductId(it).setProductType(BillingClient.ProductType.SUBS).build() }
        c.queryProductDetailsAsync(QueryProductDetailsParams.newBuilder().setProductList(ask).build()) { r, got ->
          if (r.responseCode != Code.OK) promise.reject("PLAY_${r.responseCode}", "Google Play gave no prices", null)
          else promise.resolve(got.productDetailsList.flatMap { d ->
            details[d.productId] = d
            d.subscriptionOfferDetails.orEmpty().filter { it.offerId == null }.mapNotNull { o ->
              o.pricingPhases.pricingPhaseList.lastOrNull()?.let { mapOf("product" to d.productId, "base" to o.basePlanId, "price" to it.formattedPrice, "period" to it.billingPeriod, "currency" to it.priceCurrencyCode) }
            }
          })
        }
      }
    }

    AsyncFunction("buy") { product: String, base: String, account: String, promise: Promise ->
      val act = appContext.currentActivity
      val d = details[product]
      val offer = d?.subscriptionOfferDetails?.firstOrNull { it.basePlanId == base && it.offerId == null }
      if (act == null || d == null || offer == null) promise.reject("PLAY_NONE", "This plan isn't in Google Play now", null)
      else if (buying != null) promise.reject("PLAY_BUSY", "A payment is open already", null)
      else ready(promise) { c ->
        buying = promise
        val one = BillingFlowParams.ProductDetailsParams.newBuilder().setProductDetails(d).setOfferToken(offer.offerToken).build()
        val r = c.launchBillingFlow(act, BillingFlowParams.newBuilder().setProductDetailsParamsList(listOf(one)).setObfuscatedAccountId(account).build())
        if (r.responseCode != Code.OK && buying != null) { buying = null; promise.reject("PLAY_${r.responseCode}", "Google Play couldn't open", null) }
      }
    }.runOnQueue(Queues.MAIN)

    /** What this Google account has now: asked when the plans page opens, so a payment that was finished while the app was closed is never lost. */
    AsyncFunction("owned") { promise: Promise ->
      ready(promise) { c ->
        c.queryPurchasesAsync(QueryPurchasesParams.newBuilder().setProductType(BillingClient.ProductType.SUBS).build()) { r, list ->
          if (r.responseCode == Code.OK) promise.resolve(list.map(::plain)) else promise.reject("PLAY_${r.responseCode}", "Google Play gave no answer", null)
        }
      }
    }

    OnDestroy { client?.endConnection(); client = null; buying = null }
  }
}
