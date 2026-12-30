public class OrderPricing {
    public static long applyDiscountCents(long totalCents, boolean vip, long flatDiscountCents) {
        if (totalCents < 0) {
            throw new IllegalArgumentException("negative_total");
        }
        long discount = vip ? (totalCents / 10) : flatDiscountCents;
        long result = totalCents - discount;
        return result < 0 ? 0 : result;
    }

    public static void main(String[] args) {
        long res = applyDiscountCents(10000L, true, 0L);
        System.out.println("RESULT=" + res);
    }
}
