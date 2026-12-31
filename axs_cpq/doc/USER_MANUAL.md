# AXSync CPQ: Configure, Price, Quote. User Manual

Version 1.0.0 for Odoo 16, 17, 18, 19 and 20. Publisher: AXSync (https://axsync.com).

## 1. Product introduction

AXSync CPQ lets salespeople build complex, made-to-order products inside Odoo Sales. A configurator shows the
options of the product grouped in clear steps, keeps every choice compatible, prices the result while it is being
built, and turns it into a quotation line in one click. When the customer confirms, the module creates the bill of
materials and the manufacturing order with the right components and operations, or ships the components as a kit.

## 2. Product overview

| Area | What you get |
|---|---|
| Templates | Configurable products with option groups, options, quantities, compatibility rules, price rules and operations |
| Configurator | Option cards grouped by step, mandatory and default options, quantity input, live price panel, stock per option, issues shown on the option |
| Quotation | Create Quotation or Add to Quotation in one click, a product description listing every choice, Reconfigure from the quotation line |
| Manufacturing | One product and one bill of materials per configuration, manufacturing or kit, a manufacturing order with operations when the quotation is confirmed |
| Control | Locked configurations after confirmation, stock check policy, access by salesperson, company rules |
| Reporting | Configuration Summary PDF, configurations list, CPQ Analysis pivot and graph |

## 3. Main benefits

- Faster quotes: no spreadsheet or manual price calculation for custom products.
- Fewer errors: incompatible or incomplete configurations cannot be quoted or confirmed.
- Consistent prices: component prices follow the pricelist of the customer, with markup and automatic discounts.
- Production ready: the shop floor receives the exact bill of materials and operations of what was sold.
- Familiar: everything happens in Odoo Sales and Manufacturing, with standard quotations, deliveries and
  manufacturing orders.

## 4. Complete feature list

1. CPQ templates linked to a product, with base price, markup and description.
2. Option groups with Choose one or Choose several, required groups, minimum and maximum number of choices, help.
3. Options linked to component products: mandatory (always included), selected by default, description.
4. Default, minimum and maximum quantity per option, with a quantity the salesperson can change.
5. Option prices from the product price and pricelist, a fixed price, or included at no cost.
6. Compatibility rules: an option requires one of several options, or is not compatible with them, with a custom
   message.
7. Validation of groups, quantities and rules while configuring, with the issue shown on the option and the group.
8. Live price panel: base price, options, markup, discounts and total.
9. Price rules: percentage or amount discounts from a quantity, or when a set of options is chosen together.
10. Live stock per option (free quantity), with shortages shown and an optional block.
11. Create Quotation for a customer, or Add to Quotation from an existing quotation, in one click.
12. Quotation line description listing the chosen options and notes.
13. Reconfigure from the quotation line and Update Quotation.
14. One product and one bill of materials per configuration, updated when the configuration changes.
15. Manufacture or kit bills of materials, or a decision from the selection (options that need assembly or
    operations make a manufactured product).
16. Operations on the template, always or only with an option, editable on each configuration, copied to the bill of
    materials and the work orders.
17. Manufacturing order created and confirmed when the quotation is confirmed.
18. Cancelling the quotation cancels manufacturing orders that have not started; setting it back to quotation
    reopens the configuration.
19. Locked configurations after confirmation; duplicate to start a new one.
20. Configuration Summary PDF.
21. Configurations list, CPQ Analysis pivot and graph, smart buttons on quotations, manufacturing orders and
    templates.
22. Access rules: salespeople see their own configurations, sales managers see all and manage templates, company
    rules.

## 5. Detailed explanation of every feature

### 5.1 CPQ templates

**What it does.** A template describes one configurable product: what can be chosen, how it is priced and how it is
made.

**Where.** Sales > CPQ > Templates (sales managers).

**How to configure.** Create a template, choose its Product (the configured products copy its name, category,
unit, taxes and image), set a Base Price (the price before options) and a Markup (%) added on top of the options.
The Description is shown to salespeople at the top of the configurator.

**Result.** The template appears as a card with a Configure button. The Configurations button counts the
configurations made from it.

**Example.** "Custom Workstation" with a base price of 150.00 for assembly and testing and a 12 % markup.

### 5.2 Option groups and options

**What it does.** Groups are the steps of the configurator (Case, Processor, Memory). Each group holds options, and
each option is a component product.

**How to configure.** On the Option Groups tab, add a group and set:

- Selection: Choose one (radio style) or Choose several (checkbox style).
- Required: at least one option must be chosen.
- Minimum Choices and Maximum Choices (0 means no limit).
- Help: guidance shown under the group title.

In the group, add options with their Component, Name, Description and:

- Mandatory: always included, cannot be removed (a lock is shown).
- Selected by Default: chosen when a configuration starts.
- Default, Minimum and Maximum Quantity, and Quantity Can Be Changed.
- Price: Product price (pricelist), Fixed price, or Included.
- Needs Assembly: used by the "Decide from the selection" policy.

**Common problems.** The default quantity must be between the minimum and the maximum, and a Choose one group
cannot require more than one choice; the module refuses such settings with a message.

### 5.3 Compatibility rules

**What it does.** Keeps configurations technically possible.

**Where.** Template > Compatibility Rules tab.

**How to configure.** Choose the option in When Selected, the Rule (Requires one of, or Is not compatible with), the
Options it concerns, and optionally a Message. Save the template after adding options so they can be chosen here.

**Result.** In the configurator, a broken rule shows its message at the top and marks the option concerned. The
configuration cannot be quoted or confirmed until it is solved.

**Example.** "The 16-core processor requires the liquid cooler." and "The liquid cooler only fits the tempered
glass case."

### 5.4 The configurator

**Where.** Sales > CPQ > Configure Product, Configure on a template card, or Configure Product on a quotation.

**How to use.**

1. Choose the Configurable Product. Its groups and options appear as cards, with defaults and mandatory options
   selected.
2. Choose the Customer and the Quantity (from a quotation, the customer and pricelist come from it).
3. Click cards to select or remove options. In a Choose one group, choosing an option removes the previous one.
4. Change the quantity of an option in its card where allowed.
5. Follow the price panel on the right and the stock shown on each card.
6. Fix any issue shown in the yellow box: the group or option concerned is marked in red.
7. Click Create Quotation (or Add to Quotation, or Update Quotation).

Reset to Defaults restores the default options. Print Summary prints the configuration. Notes are added to the
quotation line. On small screens the price panel moves below the options.

### 5.5 Live pricing and price rules

**What it does.** The unit price is: base price + options + markup on options - discounts. The total multiplies by
the quantity.

- Product price options use the pricelist of the configuration (of the quotation when it comes from one), for the
  quantity needed; without a pricelist the sales price of the component is used.
- Fixed price options use their price, converted to the pricelist currency.
- Included options cost nothing.

**Price rules** (Template > Price Rules) give a percentage or an amount per unit. A rule applies from its From
Quantity and, when When All Selected has options, only when all of them are chosen. Several rules add up; the
discount never exceeds the price. The names of the applied rules are shown under Discount.

**Example.** "Volume 5+": 8 % from 5 units. "Creator bundle": 120.00 off with the Pro graphics card and the 16-core
processor.

### 5.6 Stock check

Each card of a stored component shows its free quantity ("28 in stock"). When the configuration needs more than is
free (option quantity times configuration quantity), the stock is shown in orange and a note appears above the
options. In Settings, Component Stock offers No stock check, Show shortages (default) or Block quotations with
shortages.

### 5.7 Quotations

**Create Quotation** creates a quotation for the customer with one line for the configured product. **Add to
Quotation** adds the line to the quotation the configurator was opened from. The line shows the product
("Custom Workstation (CPQ/00005)"), every chosen option and the notes, and uses the configured unit price.

Changing the quantity on the quotation line updates the configuration quantity and its price (quantity price rules
apply). The Reconfigure button on the line opens the configuration; after changes, Update Quotation updates the
same line, product and bill of materials. Removing the line sets the configuration back to draft.

The quotation shows a Configurations button, and after confirmation a CPQ Manufacturing button.

### 5.8 Bills of materials and manufacturing orders

Each configuration gets its own product (reference CPQ/00005) and its own bill of materials with the chosen
components and quantities. Service options (warranty, setup) are priced but are not components.

Template > Manufacturing tab:

- Bill of Materials: Manufacture, Kit, or Decide from the selection (manufacture when an option that needs assembly
  is chosen or an operation applies, otherwise a kit).
- Salespeople Can Change the Type: allows the choice on each configuration.
- Create Manufacturing Orders: create one when the quotation is confirmed.
- Operations: name, work center, duration in minutes and an optional option (Only With Option).

On the configuration, the Operations tab lists the operations that apply to the selection; they can be edited and
are kept when other options change. They become the operations of the bill of materials and the work orders of the
manufacturing order. Kits have no operations: the delivery contains the components.

When the quotation is confirmed, a manufacturing order is created with the configured product, its bill of
materials and the quotation quantity, with the quotation as source. With Confirm Manufacturing Orders in Settings,
it is confirmed at once. The manufacturing order shows a Configuration button.

### 5.9 Confirmation, cancellation and duplication

Confirming the quotation checks every configuration again and locks it (Confirmed). A locked configuration cannot be
changed or deleted; Duplicate creates a new draft with the same choices. Cancelling the quotation marks the
configuration Cancelled and cancels its manufacturing orders that are still draft or confirmed. Setting the
quotation back to quotation reopens it (Quoted).

### 5.10 Reports and analysis

- Print Summary: a PDF with the customer, quotation, quantity, options with prices, operations, notes and the price
  breakdown.
- Sales > CPQ > Configurations: list with filters (mine, draft, quoted, confirmed) and grouping.
- Sales > Reporting > CPQ Analysis: pivot and graph of configured amounts by product and status.

## 6. AXSync exclusive enhancements

- Option cards with live stock, price, quantity and issue on each option, grouped by step.
- Price rules for quantities and option bundles, with the applied discounts named.
- Markup on options and fixed or included option prices.
- Operations that apply only with a given option, editable per configuration.
- Automatic choice between manufactured product and kit from the selection.
- Reconfigure from the quotation line with Update Quotation.
- Configuration Summary PDF and CPQ Analysis.
- Stock check policy with an optional block.

## 7. System requirements

- Odoo 16, 17, 18, 19 or 20.
- Sales and Manufacturing (installed automatically with the module; Inventory and Invoicing come with them).

## 8. Installation instructions

1. Copy the axs_cpq folder for your Odoo version into an addons path.
2. Restart Odoo, activate developer mode and click Update Apps List in Apps.
3. Search for AXSync CPQ and install it.
4. Open Sales > CPQ > Templates to create the first configurable product.

On Odoo.sh, add the module to your repository branch; it is installed like any custom module.

## 9. Step-by-step configuration

1. Create the component products (stored products for parts, services for warranty or setup) and the product to
   sell.
2. Create work centers in Manufacturing if the product is manufactured.
3. Create the template: product, base price, markup, description.
4. Add the option groups in the order of the configurator, then their options.
5. Save, then add compatibility rules and price rules.
6. On the Manufacturing tab choose the bill of materials policy and add operations.
7. In Sales > Configuration > Settings, under Configure, Price, Quote, choose the stock check and whether
   manufacturing orders are confirmed.
8. Click Configure on the template to test it.

## 10. Complete user manual

**Salesperson.** Open a quotation and click Configure Product, or use Sales > CPQ > Configure Product. Choose the
product, click the options the customer wants, adjust quantities, check the price and click Create Quotation or Add
to Quotation. To change it later, click Reconfigure on the quotation line, change the options and click Update
Quotation. Send and confirm the quotation as usual.

**Production.** Manufacturing orders from configured products appear in Manufacturing with the quotation as
source. Open Configuration on the order to see the customer's choices.

**Sales manager.** Maintain templates, rules and prices, follow CPQ Analysis, and see all configurations.

## 11. Administrator guide

- CPQ Manager is given to sales administrators and lets users manage templates, options and rules.
- Salespeople (own documents) see their configurations; salespeople with all documents see all.
- Manufacturing users can read configurations.
- Configured products and bills of materials are created by the module with the needed rights after the
  salesperson's rights on the configuration are checked.
- The configuration reference uses the sequence Product Configuration (prefix CPQ/).
- In several companies, templates and configurations follow their company.

## 12. Real-world usage examples

- A computer assembler sells workstations with processor, memory, graphics, storage and services, manufactured with
  assembly and test operations.
- A furniture maker sells standing desks as kits: frame, top size and accessories delivered for assembly on site.
- A machine builder quotes conveyors with motor, length options and safety packages, with volume discounts.
- A signage company offers sizes, materials and installation, with fixed installation prices.

## 13. Practical workflows

**Quote to production.** Configure, Create Quotation, send, confirm; the manufacturing order is created and
confirmed; produce; deliver; invoice.

**Customer changes their mind.** Reconfigure from the quotation line, change the options, Update Quotation, send the
new version.

**Repeat order.** Open the previous configuration, Duplicate, adjust, Create Quotation.

## 14. Security and permissions

| Role | Templates | Configurations | Manufacturing |
|---|---|---|---|
| Salesperson (own documents) | Read | Own, create, change, delete drafts | Through the module on confirmation |
| Salesperson (all documents) | Read | All | Through the module on confirmation |
| Sales administrator (CPQ Manager) | Full | All | Through the module on confirmation |
| Manufacturing user | Read | Read | Standard rights |

Every action checks the user's rights on the configuration. Templates and configurations follow the allowed
companies of the user.

## 15. Performance considerations

Measured on a template with 300 options in 15 groups and 30 rules (single run on Odoo 16, 18 and 20): validating a
configuration took 89 to 165 ms, creating the quotation with its product and bill of materials 428 to 731 ms, and
confirming it with the manufacturing order 649 to 1,115 ms. Times depend on your server. Keep groups focused: many
small groups are easier to use than one long list.

## 16. Troubleshooting

| Problem | Solution |
|---|---|
| No options appear | The template has no option groups or options yet |
| Create Quotation is refused | Read the yellow box: a group, quantity, rule or stock shortage (when blocking) needs attention; or choose a customer |
| The quotation cannot be confirmed | A configuration on it became invalid (for example a rule was added); reconfigure it |
| No manufacturing order | The bill of materials is a kit, or Create Manufacturing Orders is off on the template |
| The manufacturing order is in draft | Turn on Confirm Manufacturing Orders in Settings |
| Rules cannot use an option | Save the template after adding options |
| A configuration cannot be changed | It is confirmed; duplicate it |

## 17. Frequently asked questions

**Do customers need to see the options?**
The quotation line lists every chosen option, so the quotation and its PDF show the configuration.

**Are prices taken from the pricelist?**
Yes, for options priced with the product price. Fixed and included options keep their price.

**Can one option change the price of another?**
Use price rules to give a discount when options are chosen together.

**Does every configuration create a new product?**
Yes. Each quoted configuration has its own product and bill of materials, so production and delivery follow exactly
what was sold.

**Can I sell a configured product as a kit?**
Yes. Choose Kit on the template; the delivery then contains the components and no manufacturing order is made.

**What happens to services such as warranty?**
They are priced on the quotation line but are not components of the bill of materials.

**Can salespeople change a confirmed configuration?**
No. It is locked; they can duplicate it.

**What if a component is out of stock?**
By default the shortage is shown and the product can still be quoted; you can block such quotations in Settings.

**Can operations depend on the options?**
Yes. Set Only With Option on the operation.

**Is a configurator available on the website?**
No. This module is for sales users in the Odoo backend.

**Does it work with several companies?**
Yes. Templates and configurations belong to a company and follow its settings.

**What happens when the quotation is cancelled?**
The configuration is marked cancelled and its manufacturing orders that have not started are cancelled.

## 18. Supported versions

Odoo 16.0, 17.0, 18.0, 19.0 and 20.0, one branch per version with the same features.

## 19. Version-specific limitations

- Product types differ between versions (stored product type up to Odoo 17, a stored flag from Odoo 18); the module
  sets the right values.
- Without a pricelist on the quotation (possible on Odoo 19 and 20), option prices use the sales price of the
  components.
- The look of icons and settings follows each version of Odoo.

## 20. Technical information

Module axs_cpq, depends on sale_management and sale_mrp. See TECHNICAL.md for models, rules, security and tests.

## 21. Release notes

1.0.0: first release with all features in this manual, for Odoo 16 to 20.

## 22. Support

AXSync, hunain@axsync.com, https://axsync.com. Please include the Odoo version, the steps and a screenshot.
