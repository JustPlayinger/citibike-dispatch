import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.*;
import java.io.*;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.zip.GZIPOutputStream;
import org.apache.spark.*;
import org.apache.spark.api.java.*;
import org.apache.spark.scheduler.*;
import org.apache.spark.executor.TaskMetrics;
import scala.Tuple2;

/** Same Q3 business rules as BikeJobs. One Spark context, one complete cold lineage per trial. */
public class BikeSpark {
    static final int P=64;
    static final String CONFLICT="!";
    static final LocalDate START=LocalDate.of(2025,9,1);
    static final ThreadLocal<MessageDigest> SHA=ThreadLocal.withInitial(()->{
        try {return MessageDigest.getInstance("SHA-256");} catch(Exception e){throw new IllegalStateException(e);}
    });
    static String hash(String s){
        return Base64.getEncoder().encodeToString(SHA.get().digest(s.getBytes(StandardCharsets.UTF_8)));
    }
    static Iterator<Tuple2<String,String>> parse(String line){
        if(line.startsWith("ride_id,"))return Collections.emptyIterator();
        String[] a=BikeJobs.csv(line);
        if(a.length!=13 || a[0].trim().isEmpty() || a[5].trim().isEmpty() || a[7].trim().isEmpty())
            return Collections.emptyIterator();
        try {
            if(LocalDateTime.parse(a[3].replace(' ','T')).isBefore(LocalDateTime.parse(a[2].replace(' ','T'))))
                return Collections.emptyIterator();
        }catch(java.time.DateTimeException ex){return Collections.emptyIterator();}
        String pair=a[5]+"\t"+BikeJobs.Dedup.hour(a[2])+"\t"+a[7]+"\t"+BikeJobs.Dedup.hour(a[3]);
        return Collections.singletonList(new Tuple2<>(a[0],pair+"\t"+hash(line))).iterator();
    }
    // High 32 bits = departures. Low 32 bits = arrivals. Total Q3 lines < 2^31.
    static Iterator<Tuple2<String,Long>> events(String row){
        if(row.equals(CONFLICT))return Collections.emptyIterator();
        int cut=row.indexOf('\t',row.indexOf('\t')+1)+3;
        return Arrays.asList(new Tuple2<>(row.substring(0,cut),1L<<32),
                             new Tuple2<>(row.substring(cut+1,row.lastIndexOf('\t')),1L)).iterator();
    }
    static String summarize(Tuple2<String,Iterable<Tuple2<String,Long>>> group){
        String id=group._1;
        TreeMap<String,Long> hours=new TreeMap<>();
        for(Tuple2<String,Long> t:group._2)hours.put(t._1,t._2);
        Map<LocalDate,Integer> net=new HashMap<>();
        long dep=0,arr=0;
        StringBuilder b=new StringBuilder();
        for(Map.Entry<String,Long> e:hours.entrySet()){
            String h=e.getKey();
            int out=(int)(e.getValue()>>>32),in=e.getValue().intValue();
            dep+=out;arr+=in;
            b.append(id).append('\t').append(h).append('\t').append(out).append('\t').append(in).append('\n');
            if(h.endsWith("\t07")||h.endsWith("\t08"))
                net.merge(LocalDate.parse(h.substring(0,10)),out-in,Integer::sum);
        }
        String hourly=hash(b.toString()); b.setLength(0);
        int count=0;
        if(hours.firstKey().compareTo("2025-09-01")<0){
            for(LocalDate d=START; d.getMonthValue()==9;d=d.plusDays(1)){
                if(d.getDayOfWeek().getValue()>5)continue;
                int total=0;
                for(int i=1;i<=4;i++)total+=net.getOrDefault(d.minusWeeks(i),0);
                b.append(id).append('\t').append(d).append('\t').append(net.getOrDefault(d.minusWeeks(1),0))
                 .append('\t').append(total/4.0).append('\n');
                count++;
            }
        }
        return id+"\t"+dep+"\t"+arr+"\t"+hours.size()+"\t"+count+"\t"+hourly+"\t"+hash(b.toString());
    }
    static class Metrics extends SparkListener {
        final Map<String,Integer> hosts=new TreeMap<>();
        long shuffle,remote,maxTask,failed,read;
        public synchronized void onTaskEnd(SparkListenerTaskEnd e){
            if(!e.taskInfo().successful()){failed++;return;}
            hosts.merge(e.taskInfo().host(),1,Integer::sum);
            TaskMetrics m=e.taskMetrics();
            shuffle+=m.shuffleWriteMetrics().bytesWritten();
            remote+=m.shuffleReadMetrics().remoteBytesRead();
            read+=m.inputMetrics().bytesRead();
            maxTask=Math.max(maxTask,e.taskInfo().duration());
        }
        synchronized String report(){
            StringBuilder s=new StringBuilder();
            hosts.forEach((k,v)->s.append(k).append(':').append(v).append(','));
            String result=hosts.size()+"\t"+shuffle+"\t"+remote+"\t"+maxTask+"\t"+failed+"\t"+read+"\t"+s;
            hosts.clear(); shuffle=remote=maxTask=failed=read=0;
            return result;
        }
    }
    public static void main(String[] args)throws Exception{
        int n=Integer.parseInt(args[1]),cores=Integer.parseInt(args[2]),runs=Integer.parseInt(args[3]);
        SparkConf conf=new SparkConf().setMaster(args[0]).setAppName("BikeQ3")
           .set("spark.cores.max",""+n*cores).set("spark.executor.cores",""+cores)
           .set("spark.executor.memory","5g").set("spark.default.parallelism","64")
           .set("spark.serializer","org.apache.spark.serializer.KryoSerializer")
           .set("spark.hadoop.fs.defaultFS","file:///").set("spark.ui.enabled","false")
           .set("spark.locality.wait","0s").set("spark.speculation","false")
           .set("spark.driver.host",System.getenv("SPARK_LOCAL_IP"))
           .set("spark.driver.bindAddress",System.getenv("SPARK_LOCAL_IP"))
           .set("spark.jars","local:"+Paths.get("spark-bike.jar").toAbsolutePath());
        String files=Paths.get("data/csv").toAbsolutePath().toUri().toString()+"*.csv";
        Metrics metrics=new Metrics();
        try(JavaSparkContext sc=new JavaSparkContext(conf)){
            sc.setLogLevel("WARN");
            sc.sc().addSparkListener(metrics);
            for(int i=0;i<90 && sc.sc().getExecutorMemoryStatus().size()<n+1;i++)Thread.sleep(1000);
            if(sc.sc().getExecutorMemoryStatus().size()!=n+1)throw new Exception("Required executors unavailable");
            System.out.println("APP\t"+sc.sc().applicationId()+"\t"+sc.version()+"\t"+n+"\t"+cores);
            for(int trial=0;trial<=runs;trial++){
                long t=System.nanoTime();
                JavaPairRDD<String,String> unique=sc.textFile(files,P).flatMapToPair(BikeSpark::parse)
                    .reduceByKey((a,b)->a.equals(b)?a:CONFLICT,P);
                JavaPairRDD<String,Long> hourly=unique.values().flatMapToPair(BikeSpark::events)
                    .reduceByKey((a,b)->a+b,P);
                List<String> result=new ArrayList<>(hourly.mapToPair(tup->{
                    int sep=tup._1.indexOf('\t');
                    return new Tuple2<>(tup._1.substring(0,sep),new Tuple2<>(tup._1.substring(sep+1),tup._2));
                }).groupByKey(P).map(BikeSpark::summarize).collect());
                Collections.sort(result);
                long[] totals=new long[4];
                for(String row:result){
                    String[] cols=row.split("\t");
                    for(int i=0;i<4;i++)totals[i]+=Long.parseLong(cols[i+1]);
                }
                String data=String.join("\n",result)+"\n";
                Files.write(Paths.get("summary-"+trial+".tsv"),data.getBytes(StandardCharsets.UTF_8));
                String digest=hash(data);
                double seconds=(System.nanoTime()-t)/1e9;
                sc.sc().listenerBus().waitUntilEmpty(15000);
                System.out.printf(Locale.ROOT,"RESULT\t%d\t%d\t%.4f\t%d\t%d\t%d\t%d\t%s\t%s%n",n,trial,seconds,
                       totals[0],totals[1],totals[2],totals[3],digest,metrics.report());
            }
        }
    }
}
