public class LiveDemoServer {
    public static final String BUILD_COMMIT = "a7e95cf";

    public static void main(String[] args) throws Exception {
        System.out.println("LIVE_READY PID=" + ProcessHandle.current().pid() + " COMMIT=" + BUILD_COMMIT);
        System.out.flush();
        long end = System.currentTimeMillis() + 15000;
        while (System.currentTimeMillis() < end) {
            Thread.sleep(200);
        }
    }
}
