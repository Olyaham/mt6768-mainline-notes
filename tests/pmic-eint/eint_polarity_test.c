// SPDX-License-Identifier: GPL-2.0
/*
 * Temporarily change the trigger polarity of IRQ 172 / EINT 144 and restore it.
 *
 * This is a diagnostic, not a fix. The module refuses to touch any interrupt
 * that is not the expected mt-eint line, restores the original trigger after
 * five seconds, and restores it again on unload. It does not touch PMIC
 * registers.
 */
#include <linux/delay.h>
#include <linux/err.h>
#include <linux/irq.h>
#include <linux/kthread.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/string.h>

#define TEST_IRQ 172
#define TEST_EINT 144
#define AUTO_RESTORE_MS 5000
#define RESTORE_POLL_MS 100

static DEFINE_MUTEX(restore_lock);
static struct task_struct *restore_task;
static unsigned int original_type;
static bool type_changed;

static int restore_original_type(const char *reason)
{
	int ret = 0;

	mutex_lock(&restore_lock);
	if (type_changed) {
		ret = irq_set_irq_type(TEST_IRQ, original_type);
		if (!ret) {
			type_changed = false;
			pr_info("eint_polarity_test: restored IRQ%u type=0x%x (%s)\n",
				TEST_IRQ, original_type, reason);
		} else {
			pr_err("eint_polarity_test: FAILED to restore IRQ%u type=0x%x (%s): %d\n",
			       TEST_IRQ, original_type, reason, ret);
		}
	}
	mutex_unlock(&restore_lock);

	return ret;
}

static int restore_thread(void *unused)
{
	unsigned int elapsed;

	for (elapsed = 0; elapsed < AUTO_RESTORE_MS; elapsed += RESTORE_POLL_MS) {
		if (kthread_should_stop())
			return 0;
		msleep_interruptible(RESTORE_POLL_MS);
	}

	if (!kthread_should_stop())
		restore_original_type("5-second safety timeout");

	return 0;
}

static int __init eint_polarity_test_init(void)
{
	struct irq_data *data;
	struct irq_chip *chip;
	unsigned int hwirq, type;
	int ret;

	data = irq_get_irq_data(TEST_IRQ);
	if (!data) {
		pr_err("eint_polarity_test: IRQ%u does not exist\n", TEST_IRQ);
		return -ENODEV;
	}

	chip = irq_data_get_irq_chip(data);
	hwirq = irqd_to_hwirq(data);
	type = irqd_get_trigger_type(data);
	if (!chip || strcmp(chip->name, "mt-eint") || hwirq != TEST_EINT ||
	    type != IRQ_TYPE_LEVEL_HIGH) {
		pr_err("eint_polarity_test: refusing unexpected IRQ%u (chip=%s hwirq=%u type=0x%x)\n",
		       TEST_IRQ, chip && chip->name ? chip->name : "none",
		       hwirq, type);
		return -EINVAL;
	}

	original_type = type;
	ret = irq_set_irq_type(TEST_IRQ, IRQ_TYPE_LEVEL_LOW);
	if (ret) {
		pr_err("eint_polarity_test: cannot set IRQ%u level-low: %d\n",
		       TEST_IRQ, ret);
		return ret;
	}

	type_changed = true;
	pr_info("eint_polarity_test: IRQ%u EINT%u changed level-high -> level-low; auto-restore in %u ms or on rmmod\n",
		TEST_IRQ, TEST_EINT, AUTO_RESTORE_MS);

	restore_task = kthread_run(restore_thread, NULL,
				   "eint-pol-rollback");
	if (IS_ERR(restore_task)) {
		ret = PTR_ERR(restore_task);
		restore_task = NULL;
		restore_original_type("rollback-thread creation failure");
		return ret;
	}

	return 0;
}

static void __exit eint_polarity_test_exit(void)
{
	if (restore_task) {
		kthread_stop(restore_task);
		restore_task = NULL;
	}
	restore_original_type("module unload");
}

module_init(eint_polarity_test_init);
module_exit(eint_polarity_test_exit);

MODULE_DESCRIPTION("Temporary reversible MT6768 EINT144 polarity test");
MODULE_LICENSE("GPL");
