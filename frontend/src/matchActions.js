export function matchActions(item, isLeader) {
  if (!isLeader || !item.can_change) return []
  const actions = []
  if (!item.proposal_from_us && (item.status === 'pending' || item.proposed_schedule)) {
    if (item.proposed_schedule || item.schedule) actions.push('accept')
    actions.push('decline')
  }
  if (item.proposed_schedule && item.proposal_from_us) actions.push('withdraw')
  actions.push('reschedule', 'cancel')
  return actions
}

export const actionLabels = {
  accept: 'Accept proposal', decline: 'Decline proposal', cancel: 'Cancel match',
  reschedule: 'Propose new schedule', withdraw: 'Withdraw proposal',
}
