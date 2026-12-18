import java.io.IOException;
import java.time.*;
import java.util.*;
import org.apache.hadoop.conf.*;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.*;
import org.apache.hadoop.mapreduce.*;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;
import org.apache.hadoop.util.*;

/** Three MapReduce stages, using only the cluster Hadoop APIs and JDK 8+. */
public class BikeJobs extends Configured implements Tool {
    enum Quality { HEADER, MALFORMED, BAD_TIME, BAD_ID, MISSING_STATION, DUPLICATES, CONFLICT_ROWS, UNIQUE }
    // Input contract: one CSV record per line, including quoted commas and doubled quotes.
    static String[] csv(String row) {
        if(row.indexOf('"')<0) return row.split(",",-1);
        List<String> cols=new ArrayList<>();
        StringBuilder s=new StringBuilder();
        boolean quoted=false;
        for(int i=0;i<row.length();i++){
            char c=row.charAt(i);
            if(c=='"'){
                if(quoted && i+1<row.length() && row.charAt(i+1)=='"'){s.append('"');i++;}
                else quoted=!quoted;
            } else if(c==','&&!quoted){ cols.add(s.toString());s.setLength(0); }
            else s.append(c);
        }
        if(quoted) return new String[0];
        cols.add(s.toString());
        return cols.toArray(new String[0]);
    }
    public static class ReadRide extends Mapper<LongWritable,Text,Text,Text>{
        public void map(LongWritable k,Text v,Context c)throws IOException,InterruptedException{
            String s=v.toString();
            if(s.startsWith("\ufeff"))s=s.substring(1);
            if(s.startsWith("ride_id,")){c.getCounter(Quality.HEADER).increment(1);return;}
            String[] a=csv(s);
            if(a.length!=13){c.getCounter(Quality.MALFORMED).increment(1);return;}
            if(a[0].trim().isEmpty()){c.getCounter(Quality.BAD_ID).increment(1);return;}
            try{
                LocalDateTime start=LocalDateTime.parse(a[2].replace(' ','T'));
                LocalDateTime end=LocalDateTime.parse(a[3].replace(' ','T'));
                if(end.isBefore(start))throw new DateTimeException("negative interval");
            }catch(DateTimeException e){c.getCounter(Quality.BAD_TIME).increment(1);return;}
            if(a[5].trim().isEmpty()||a[7].trim().isEmpty()){
                c.getCounter(Quality.MISSING_STATION).increment(1);return;
            }
            c.write(new Text(a[0]),new Text(s));
        }
    }
    public static class Dedup extends Reducer<Text,Text,Text,Text>{
        public void reduce(Text k,Iterable<Text> values,Context c)throws IOException,InterruptedException{
            Text first=null; int n=0; boolean conflict=false;
            for(Text t:values){
                if(first==null) first=new Text(t);
                else if(!first.equals(t)) conflict=true;
                n++;
            }
            if(conflict){c.getCounter(Quality.CONFLICT_ROWS).increment(n);return;}
            c.getCounter(Quality.DUPLICATES).increment(n-1);
            c.getCounter(Quality.UNIQUE).increment(1);
            String[] a=csv(first.toString());
            c.write(k,new Text(a[5]+"\t"+hour(a[2])+"\t"+a[7]+"\t"+hour(a[3])));
        }
        static String hour(String t){return t.substring(0,10)+"\t"+t.substring(11,13);}
    }
    public static class Events extends Mapper<LongWritable,Text,Text,Text>{
        static final Text OUT=new Text("1\t0"), IN=new Text("0\t1");
        public void map(LongWritable k,Text v,Context c)throws IOException,InterruptedException{
            String s=v.toString();
            int start=s.indexOf('\t')+1, cut=s.indexOf('\t',s.indexOf('\t',start)+1)+3;
            c.write(new Text(s.substring(start,cut)),OUT);
            c.write(new Text(s.substring(cut+1)),IN);
        }
    }
    public static class Counts extends Reducer<Text,Text,Text,Text>{
        public void reduce(Text k,Iterable<Text> values,Context c)throws IOException,InterruptedException{
            long out=0,in=0;
            for(Text v:values){
                String s=v.toString(); int p=s.indexOf('\t');
                out+=Long.parseLong(s.substring(0,p)); in+=Long.parseLong(s.substring(p+1));
            }
            c.write(k,new Text(out+"\t"+in));
        }
    }
    public static class Days extends Mapper<LongWritable,Text,Text,Text>{
        public void map(LongWritable k,Text v,Context c)throws IOException,InterruptedException{
            String[] a=v.toString().split("\t");
            boolean peak=a[2].equals("07")||a[2].equals("08");
            // Emit even off-peak observations to retain stations with zero morning traffic.
            c.write(new Text(a[0]),new Text(a[1]+"\t"+(peak?a[3]+"\t"+a[4]:"0\t0")));
        }
    }
    public static class Predict extends Reducer<Text,Text,Text,Text>{
        LocalDate from,until;
        protected void setup(Context c){
            from=LocalDate.parse(c.getConfiguration().get("bike.start","2025-09-01"));
            until=LocalDate.parse(c.getConfiguration().get("bike.end","2025-10-01"));
        }
        public void reduce(Text k,Iterable<Text> values,Context c)throws IOException,InterruptedException{
            TreeMap<LocalDate,Integer> series=new TreeMap<>();
            for(Text v:values){
                String[] a=v.toString().split("\t");
                series.merge(LocalDate.parse(a[0]),Integer.parseInt(a[1])-Integer.parseInt(a[2]),Integer::sum);
            }
            if(!series.firstKey().isBefore(from))return;
            for(LocalDate d=from;d.isBefore(until);d=d.plusDays(1)){
                if(d.getDayOfWeek().getValue()>5)continue;
                int sum=0;
                for(int i=1;i<=4;i++) sum+=series.getOrDefault(d.minusWeeks(i),0);
                c.write(k,new Text(d+"\t"+series.getOrDefault(d.minusWeeks(1),0)+"\t"+sum/4.0));
            }
        }
    }
    private void stage(String name,Class<? extends Mapper> mapper,Class<? extends Reducer> reducer,
                       Path input,Path output)throws Exception{
        Job job=Job.getInstance(getConf(),"bike-"+name);
        job.setJarByClass(BikeJobs.class);
        job.setMapperClass(mapper); job.setReducerClass(reducer);
        if(name.equals("B")&&getConf().getBoolean("bike.combine",true))job.setCombinerClass(Counts.class);
        job.setOutputKeyClass(Text.class);job.setOutputValueClass(Text.class);
        job.setNumReduceTasks(getConf().getInt("bike.reducers",4));
        FileInputFormat.addInputPath(job,input);FileOutputFormat.setOutputPath(job,output);
        long t=System.nanoTime();
        if(!job.waitForCompletion(true))throw new IOException("Stage "+name+" failed");
        Counters counts=job.getCounters();
        System.out.printf(Locale.ROOT,"STAGE\t%s\t%s\t%.3f\t%d\t%d\t%d\t%d\t%d%n",name,job.getJobID(),
            (System.nanoTime()-t)/1e9, counts.findCounter(TaskCounter.MAP_INPUT_RECORDS).getValue(),
            counts.findCounter(TaskCounter.REDUCE_OUTPUT_RECORDS).getValue(),
            counts.findCounter(TaskCounter.REDUCE_SHUFFLE_BYTES).getValue(),
            counts.findCounter(TaskCounter.COMBINE_INPUT_RECORDS).getValue(),
            counts.findCounter(TaskCounter.COMBINE_OUTPUT_RECORDS).getValue());
        if(name.equals("A"))for(Quality m:Quality.values())System.out.println("QUALITY\t"+m+"\t"+counts.findCounter(m).getValue());
    }
    public int run(String[] args)throws Exception{
        if(args.length!=2||getConf().getInt("bike.reducers",4)<1)
            throw new IllegalArgumentException("BikeJobs [-Dbike.reducers=4] INPUT NEW_OUTPUT");
        Path root=new Path(args[1]),a=new Path(root,"clean"),b=new Path(root,"hourly");
        if(root.getFileSystem(getConf()).exists(root))throw new IOException("Output already exists: "+root);
        stage("A",ReadRide.class,Dedup.class,new Path(args[0]),a);
        stage("B",Events.class,Counts.class,a,b);
        stage("C",Days.class,Predict.class,b,new Path(root,"forecast"));
        return 0;
    }
    public static void main(String[] args)throws Exception{System.exit(ToolRunner.run(new BikeJobs(),args));}
}
