/* Hadoop 3.3.6 LocalDirAllocator on Windows calls this native method even in pure Java mode.
 * Delegate the three permission checks to the JDK filesystem provider. */
#include <jni.h>
JNIEXPORT jboolean JNICALL Java_org_apache_hadoop_io_nativeio_NativeIO_00024Windows_access0
  (JNIEnv *env, jclass type, jstring path, jint mode) {
    jclass bridge = (*env)->FindClass(env, "WindowsLocal");
    if (!bridge) return JNI_FALSE;
    jmethodID check = (*env)->GetStaticMethodID(env, bridge, "access", "(Ljava/lang/String;I)Z");
    if (!check) return JNI_FALSE;
    return (*env)->CallStaticBooleanMethod(env, bridge, check, path, mode);
}
