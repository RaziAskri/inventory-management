<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card budget-card">
        <label for="restock-budget" class="budget-label">
          {{ t('restocking.budgetLabel') }}:
          <strong>{{ formatCurrency(budget, currentCurrency) }}</strong>
        </label>
        <input
          id="restock-budget"
          v-model.number="budget"
          type="range"
          min="0"
          :max="maxBudget"
          step="100"
          class="budget-slider"
        />
        <div class="budget-range">
          <span>{{ formatCurrency(0, currentCurrency) }}</span>
          <span>{{ formatCurrency(maxBudget, currentCurrency) }}</span>
        </div>
      </div>

      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.budget') }}</div>
          <div class="stat-value">{{ formatCurrency(budget, currentCurrency) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.recommendedTotal') }}</div>
          <div class="stat-value">{{ formatCurrency(recommendedTotal, currentCurrency) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ formatCurrency(remaining, currentCurrency) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.itemsRecommended') }}</div>
          <div class="stat-value">{{ recommendations.length }}</div>
        </div>
      </div>

      <div v-if="orderResult" class="banner banner-success" role="status">
        <span>{{ t('restocking.orderSuccess', { orderNumber: orderResult.order_number, date: formatDate(orderResult.expected_delivery) }) }}</span>
        <router-link to="/orders" class="banner-link">{{ t('restocking.viewOrders') }}</router-link>
      </div>
      <div v-if="orderError" class="banner banner-error" role="alert">{{ orderError }}</div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommendations') }}</h3>
          <button
            type="button"
            class="po-button"
            :disabled="recommendations.length === 0 || submitting || orderResult !== null"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placingOrder') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="candidates.length === 0" class="empty-state">{{ t('restocking.noCandidates') }}</div>
        <div v-else-if="recommendations.length === 0" class="empty-state">{{ t('restocking.noRecommendations') }}</div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.itemName') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th>{{ t('restocking.table.demandGap') }}</th>
                <th>{{ t('restocking.table.quantity') }}</th>
                <th>{{ t('restocking.table.unitCost') }}</th>
                <th>{{ t('restocking.table.lineTotal') }}</th>
                <th>{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="rec in recommendations" :key="rec.item_sku" :class="{ 'partial-row': rec.partial }">
                <td><strong>{{ rec.item_sku }}</strong></td>
                <td>{{ translateProductName(rec.item_name) }}</td>
                <td>
                  <span :class="['badge', rec.trend]">{{ t(`trends.${rec.trend}`) }}</span>
                </td>
                <td>{{ rec.gap }}</td>
                <td>
                  <strong>{{ rec.quantity }}</strong>
                  <span v-if="rec.partial" class="badge warning partial-badge">{{ t('restocking.partial') }}</span>
                </td>
                <td>{{ formatCurrencyWithDecimals(rec.unit_cost, currentCurrency, 2) }}</td>
                <td><strong>{{ formatCurrencyWithDecimals(rec.line_total, currentCurrency, 2) }}</strong></td>
                <td>{{ t('restocking.days', { count: rec.lead_time_days }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted } from 'vue'
import { api } from '../api'
import { useFilters } from '../composables/useFilters'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

const BUDGET_STEP = 100

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, currentLocale, translateProductName } = useI18n()
    const { selectedLocation, selectedCategory, getCurrentFilters } = useFilters()

    const loading = ref(true)
    const error = ref(null)
    const allForecasts = ref([])
    const inventoryItems = ref([])

    const budget = ref(0) // USD
    let budgetInitialised = false

    const submitting = ref(false)
    const orderResult = ref(null)
    const orderError = ref(null)

    // Same filtering approach as Demand.vue: only restrict by inventory SKUs when a filter is active.
    const forecasts = computed(() => {
      if (selectedLocation.value === 'all' && selectedCategory.value === 'all') {
        return allForecasts.value
      }
      const validSkus = new Set(inventoryItems.value.map(item => item.sku))
      return allForecasts.value.filter(f => validSkus.has(f.item_sku))
    })

    // Items whose forecasted demand exceeds current demand. Costs are carried in integer cents
    // (unit_cents) so that all budget arithmetic is exact and never drifts below zero.
    const candidates = computed(() => {
      return forecasts.value
        .map(f => ({
          ...f,
          gap: f.forecasted_demand - f.current_demand,
          unit_cents: Math.round(f.unit_cost * 100)
        }))
        .filter(c => c.gap > 0 && c.unit_cents > 0)
    })

    // Slider upper bound: cost of fully restocking every candidate, rounded up to the next 1000 (min 1000).
    const maxBudget = computed(() => {
      const totalCents = candidates.value.reduce((sum, c) => sum + c.gap * c.unit_cents, 0)
      return Math.max(1000, Math.ceil(totalCents / 100 / 1000) * 1000)
    })

    // Greedy budget fill. Ordering: items with an 'increasing' trend come first, then larger demand
    // gaps first within each group, so the budget goes to the most urgent items. For each item we
    // order the full gap if it fits in the remaining budget; otherwise we order as many whole units
    // as still fit (floor(remaining / unit cost)) and flag the row as partial. We do not stop at the
    // first item that doesn't fit: later, cheaper or smaller items may still fit in what's left.
    const recommendations = computed(() => {
      const sorted = [...candidates.value].sort((a, b) => {
        const aInc = a.trend === 'increasing' ? 0 : 1
        const bInc = b.trend === 'increasing' ? 0 : 1
        if (aInc !== bInc) return aInc - bInc
        return b.gap - a.gap
      })

      let remainingCents = Math.round(budget.value * 100)
      const result = []
      for (const c of sorted) {
        const fullCents = c.gap * c.unit_cents
        let quantity = 0
        let partial = false
        if (fullCents <= remainingCents) {
          quantity = c.gap
        } else {
          quantity = Math.floor(remainingCents / c.unit_cents)
          partial = true
        }
        if (quantity < 1) continue
        const lineCents = quantity * c.unit_cents
        remainingCents -= lineCents
        result.push({ ...c, quantity, partial, line_total: lineCents / 100 })
      }
      return result
    })

    const recommendedTotal = computed(() => {
      const cents = recommendations.value.reduce((sum, r) => sum + Math.round(r.line_total * 100), 0)
      return cents / 100
    })

    const remaining = computed(() => {
      return Math.max(0, (Math.round(budget.value * 100) - Math.round(recommendedTotal.value * 100)) / 100)
    })

    // Set the default budget (50% of max, snapped to step) once; afterwards only clamp to the new max
    // (e.g. when filters shrink the candidate list) so user choices are not overwritten.
    const syncBudget = () => {
      if (!budgetInitialised) {
        budget.value = Math.round((maxBudget.value * 0.5) / BUDGET_STEP) * BUDGET_STEP
        budgetInitialised = true
      } else if (budget.value > maxBudget.value) {
        budget.value = maxBudget.value
      }
    }

    const loadData = async () => {
      try {
        loading.value = true
        error.value = null
        const filters = getCurrentFilters()
        const [forecastsData, inventoryData] = await Promise.all([
          api.getDemandForecasts(),
          api.getInventory({ warehouse: filters.warehouse, category: filters.category })
        ])
        allForecasts.value = forecastsData
        inventoryItems.value = inventoryData
        syncBudget()
      } catch (err) {
        error.value = 'Failed to load demand forecasts: ' + err.message
      } finally {
        loading.value = false
      }
    }

    watch([selectedLocation, selectedCategory], loadData)

    // A previous result/error no longer matches the recommendation once the budget moves.
    watch(budget, () => {
      orderResult.value = null
      orderError.value = null
    })

    const placeOrder = async () => {
      // orderResult is cleared when the budget changes, so blocking on it prevents
      // re-submitting the identical order (e.g. a double click) until the user adjusts the budget.
      if (recommendations.value.length === 0 || submitting.value || orderResult.value) return
      submitting.value = true
      orderResult.value = null
      orderError.value = null
      try {
        orderResult.value = await api.createRestockOrder({
          items: recommendations.value.map(r => ({ item_sku: r.item_sku, quantity: r.quantity })),
          budget: budget.value
        })
      } catch (err) {
        // FastAPI returns a string detail for our 400s but an array of objects for 422
        // validation errors, which would render as "[object Object]"; fall back to the generic message.
        const detail = err?.response?.data?.detail
        orderError.value = typeof detail === 'string' ? detail : t('restocking.orderError')
        console.error('Restock order error:', err)
      } finally {
        submitting.value = false
      }
    }

    const formatDate = (dateString) => {
      // Date-only ISO strings (YYYY-MM-DD) are parsed as UTC midnight, which shows as the
      // previous day in negative-UTC timezones; appending a time makes them parse as local.
      const isDateOnly = /^\d{4}-\d{2}-\d{2}$/.test(dateString || '')
      const date = new Date(isDateOnly ? `${dateString}T00:00:00` : dateString)
      if (isNaN(date.getTime())) return '-'
      const locale = currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'
      return date.toLocaleDateString(locale, { year: 'numeric', month: 'short', day: 'numeric' })
    }

    onMounted(loadData)

    return {
      t,
      currentCurrency,
      translateProductName,
      formatCurrency,
      formatCurrencyWithDecimals,
      loading,
      error,
      budget,
      maxBudget,
      candidates,
      recommendations,
      recommendedTotal,
      remaining,
      submitting,
      orderResult,
      orderError,
      placeOrder,
      formatDate
    }
  }
}
</script>

<style scoped>
.budget-card {
  padding: var(--space-5) var(--space-6);
  margin-bottom: var(--space-6);
}

.budget-label {
  display: block;
  font-size: 0.875rem;
  color: #64748b;
  margin-bottom: var(--space-3);
}

.budget-label strong {
  color: #0f172a;
}

.budget-slider {
  width: 100%;
  accent-color: #3b82f6;
}

.budget-range {
  display: flex;
  justify-content: space-between;
  font-size: 0.75rem;
  color: #64748b;
}

.banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-md);
  margin-bottom: var(--space-4);
  font-size: 0.875rem;
}

.banner-success {
  background: #d1fae5;
  color: #065f46;
  border: 1px solid #a7f3d0;
}

.banner-error {
  background: #fee2e2;
  color: #991b1b;
  border: 1px solid #fecaca;
}

.banner-link {
  color: inherit;
  font-weight: 600;
  text-decoration: underline;
}

.po-button {
  padding: var(--space-2) var(--space-4);
  border: none;
  border-radius: var(--radius-sm);
  font-size: 0.813rem;
  font-weight: 600;
  cursor: pointer;
  background: #3b82f6;
  color: white;
  transition: all 0.2s ease;
  white-space: nowrap;
}

.po-button:hover:not(:disabled) {
  background: #2563eb;
  transform: translateY(-1px);
  box-shadow: 0 2px 4px rgba(59, 130, 246, 0.3);
}

.po-button:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.partial-row {
  background: #fffbeb;
}

.partial-badge {
  margin-left: var(--space-2);
}

.empty-state {
  padding: var(--space-8);
  text-align: center;
  color: #64748b;
}
</style>
