import java.nio.file.*;
/** Only loaded by local.ps1, never packaged in the cluster JAR. */
public final class WindowsLocal {
    public static boolean access(String name, int mode) {
        Path p=Paths.get(name);
        switch(mode){
            case 1: return Files.isReadable(p);
            case 2: return Files.isWritable(p);
            case 32: return Files.isExecutable(p);
            default: return false;
        }
    }
    public static void main(String[] args)throws Exception{
        System.load(Paths.get("build/access.dll").toAbsolutePath().toString());
        BikeJobs.main(args);
    }
}
