// SPDX-License-Identifier: GPL-2.0
/*
 * Read-only snapshot of the MT6768 EINT register block.
 *
 * Diagnostic only: this module performs no MMIO writes. It prints all seven
 * ports and samples EINT 144 (port 4, bit 16) sixteen times at 1 ms intervals.
 */
#include <linux/delay.h>
#include <linux/bitops.h>
#include <linux/io.h>
#include <linux/ioport.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_address.h>

#define EINT_REG_INDEX 9
#define EINT_PHYS_BASE 0x1000b000
#define EINT_WINDOW_SIZE 0x1000
#define EINT_PORTS 7
#define EINT_PORT_STRIDE 4
#define EINT_STAT 0x000
#define EINT_MASK 0x080
#define EINT_SENS 0x140
#define EINT_SOFT 0x200
#define EINT_POL 0x300
#define EINT_DOM_EN 0x400
#define EINT_PMIC_PORT 4
#define EINT_PMIC_BIT BIT(16)

static int __init eint_readonly_init(void)
{
	struct device_node *np;
	struct resource res;
	void __iomem *base;
	unsigned int port, sample;
	u32 status, mask, sens, soft, pol, dom_en;
	int ret;

	np = of_find_compatible_node(NULL, NULL, "mediatek,mt6768-pinctrl");
	if (!np) {
		pr_err("eint_readonly: MT6768 pinctrl node not found\n");
		return -ENODEV;
	}

	ret = of_address_to_resource(np, EINT_REG_INDEX, &res);
	if (ret) {
		pr_err("eint_readonly: failed to resolve EINT resource (ret=%d)\n",
		       ret);
		of_node_put(np);
		return ret;
	}
	if (res.start != EINT_PHYS_BASE ||
	    resource_size(&res) < EINT_WINDOW_SIZE) {
		pr_err("eint_readonly: unexpected EINT resource (start=%pa size=%lu)\n",
		       &res.start, (unsigned long)resource_size(&res));
		of_node_put(np);
		return -EINVAL;
	}

	base = of_iomap(np, EINT_REG_INDEX);
	of_node_put(np);
	if (!base) {
		pr_err("eint_readonly: failed to map EINT resource %u\n",
		       EINT_REG_INDEX);
		return -ENOMEM;
	}

	pr_info("eint_readonly: read-only snapshot of EINT registers\n");
	for (port = 0; port < EINT_PORTS; port++) {
		unsigned int offset = port * EINT_PORT_STRIDE;

		status = readl(base + EINT_STAT + offset);
		mask = readl(base + EINT_MASK + offset);
		sens = readl(base + EINT_SENS + offset);
		soft = readl(base + EINT_SOFT + offset);
		pol = readl(base + EINT_POL + offset);
		dom_en = readl(base + EINT_DOM_EN + offset);
		pr_info("eint_readonly: port%u STAT=%08x MASK=%08x SENS=%08x SOFT=%08x POL=%08x DOM_EN=%08x\n",
			port, status, mask, sens, soft, pol, dom_en);
	}

	for (sample = 0; sample < 16; sample++) {
		status = readl(base + EINT_STAT +
			       EINT_PMIC_PORT * EINT_PORT_STRIDE);
		pr_info("eint_readonly: sample%u EINT144_STAT=%u port4_STAT=%08x\n",
			sample, !!(status & EINT_PMIC_BIT), status);
		msleep(1);
	}

	iounmap(base);
	return 0;
}

static void __exit eint_readonly_exit(void)
{
	pr_info("eint_readonly: unloaded; no hardware registers were written\n");
}

module_init(eint_readonly_init);
module_exit(eint_readonly_exit);

MODULE_DESCRIPTION("Read-only MT6768 EINT register diagnostic");
MODULE_LICENSE("GPL");
