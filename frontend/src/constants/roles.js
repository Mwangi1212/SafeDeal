/**
 * The account roles, matching User.Role in apps/accounts/models.py.
 * A role is chosen once at sign-up; changing it later needs a reviewed request.
 */
export const ROLES = [
  {
    value: 'buyer',
    label: 'Buyer',
    icon: 'bag-check',
    description: 'I pay for goods or services and want my money protected until they arrive.',
  },
  {
    value: 'seller',
    label: 'Seller',
    icon: 'shop',
    description: 'I sell and want proof the buyer has paid before I ship.',
  },
  {
    value: 'agent',
    label: 'Agent (broker)',
    icon: 'people',
    description: 'I arrange deals between a buyer and a seller.',
  },
]

export const roleLabel = (value) => ROLES.find((r) => r.value === value)?.label ?? 'Not chosen'
