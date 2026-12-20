"""Execute the production presentation with a bounded Android view fixture."""
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
SRC=ROOT/'modules/mcc/src'
STUBS={
 'android/app/Activity.java':'''package android.app; public class Activity {
 public boolean finishing,destroyed; public final android.view.Window window=new android.view.Window();
 public boolean isFinishing(){return finishing;} public boolean isDestroyed(){return destroyed;}
 public android.view.Window getWindow(){return window;}
 public android.content.res.Resources getResources(){return new android.content.res.Resources();}}''',
 'android/content/res/Resources.java':'''package android.content.res; public class Resources {
 public DisplayMetrics getDisplayMetrics(){return new DisplayMetrics();}
 public static class DisplayMetrics {public float density=1;}}''',
 'android/content/res/ColorStateList.java':'''package android.content.res; public class ColorStateList {
 public static ColorStateList valueOf(int c){return new ColorStateList();}}''',
 'android/graphics/Color.java':'''package android.graphics; public class Color {
 public static int WHITE=0; public static int rgb(int r,int g,int b){return 0;}}''',
 'android/graphics/Rect.java':'''package android.graphics; public class Rect {
 public int left,top,right,bottom; public Rect(){} public Rect(int l,int t,int r,int b){left=l;top=t;right=r;bottom=b;}
 public void offset(int x,int y){left+=x;right+=x;top+=y;bottom+=y;}
 public int width(){return right-left;} public int height(){return bottom-top;}
 public static boolean intersects(Rect a,Rect b){return a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom;}}''',
 'android/view/Gravity.java':'''package android.view; public class Gravity {public static int TOP=1,START=2,END=4;}''',
 'android/view/Window.java':'''package android.view; public class Window {
 public View decor=new android.widget.FrameLayout();public View getDecorView(){return decor;}}''',
 'android/view/View.java':'''package android.view; public class View {
 public Object tag,layout; public int delayed,posted;public void setTag(Object t){tag=t;}
 public boolean isAttachedToWindow(){return true;} public int getWidth(){return 320;} public int getHeight(){return 600;}
 public Object getLayoutParams(){return layout;} public void setLayoutParams(Object p){layout=p;}
 public void post(Runnable r){posted++;r.run();} public void postDelayed(Runnable r,long ms){delayed++;r.run();}
 public void getLocationOnScreen(int[] a){} public android.view.accessibility.AccessibilityNodeProvider getAccessibilityNodeProvider(){return null;}}''',
 'android/view/ViewGroup.java':'''package android.view; public class ViewGroup extends View {
 public java.util.ArrayList<View> children=new java.util.ArrayList<>();
 public int getChildCount(){return children.size();} public View getChildAt(int i){return children.get(i);}
 public View findViewWithTag(Object t){for(View v:children)if(t.equals(v.tag))return v;return null;}}
 ''',
 'android/view/accessibility/AccessibilityNodeInfo.java':'''package android.view.accessibility; public class AccessibilityNodeInfo {
 public CharSequence getText(){return null;} public CharSequence getContentDescription(){return null;}
 public void getBoundsInScreen(android.graphics.Rect r){} public int getChildCount(){return 0;}
 public AccessibilityNodeInfo getChild(int i){return null;}}''',
 'android/view/accessibility/AccessibilityNodeProvider.java':'''package android.view.accessibility; public class AccessibilityNodeProvider {
 public static final int HOST_VIEW_ID=-1; public AccessibilityNodeInfo createAccessibilityNodeInfo(int id){return null;}}''',
 'android/widget/FrameLayout.java':'''package android.widget; public class FrameLayout extends android.view.ViewGroup {
 public static class LayoutParams {public int gravity,leftMargin,topMargin;
 public LayoutParams(int w,int h,int g){gravity=g;}}
 public void addView(android.view.View v,LayoutParams p){v.setLayoutParams(p);children.add(v);}}''',
 'android/widget/Button.java':'''package android.widget; public class Button extends android.view.View {
 public Button(android.app.Activity a){} public interface Listener{void click(android.view.View v);}
 public Listener listener; public void setOnClickListener(Listener l){listener=l;}public void click(){listener.click(this);}
 public int getWidth(){return 68;}public int getHeight(){return 38;}
 public void setText(String s){}public void setContentDescription(String s){}public void setTextSize(float f){}
 public void setAllCaps(boolean b){}public void setMinWidth(int i){}public void setMinHeight(int i){}
 public void setMinimumWidth(int i){}public void setMinimumHeight(int i){}public void setTextColor(int i){}
 public void setBackgroundTintList(android.content.res.ColorStateList c){}public void setElevation(float f){}}''',
 'io/flutter/embedding/android/FlutterActivity.java':'''package io.flutter.embedding.android; public class FlutterActivity extends android.app.Activity {}''',
 'Checks.java':'''import com.mikeyphw.hooklab.modules.mcc.MccDiamondPresentation;
 import android.app.Activity;import android.widget.Button;import android.widget.FrameLayout;
 public class Checks {
 static void check(boolean c){if(!c)throw new AssertionError();}
 public static void main(String[] args){
 int[] taps={0};Runnable nav=()->taps[0]++;
 Activity a=new io.flutter.embedding.android.FlutterActivity();
 FrameLayout root=(FrameLayout)a.window.decor;
 check(!MccDiamondPresentation.attach(null,nav));
 check(!MccDiamondPresentation.attach(a,null));
 check(!MccDiamondPresentation.attach(new Activity(),nav));
 a.finishing=true;check(!MccDiamondPresentation.attach(a,nav));a.finishing=false;
 a.destroyed=true;check(!MccDiamondPresentation.attach(a,nav));a.destroyed=false;
 check(root.getChildCount()==0&&taps[0]==0);
 check(MccDiamondPresentation.attach(a,nav));check(root.getChildCount()==1&&taps[0]==0);
 Button b=(Button)root.getChildAt(0);check(b.delayed==2&&b.posted==1);
 check(!MccDiamondPresentation.attach(a,nav));check(root.getChildCount()==1&&taps[0]==0);
 b.click();check(taps[0]==1);System.out.println("MCC_PRESENTATION_FIXTURE_PASS");
 }}''',
}
class MccPresentationRuntimeTest(unittest.TestCase):
    def test_actual_presentation_with_view_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            for name,source in STUBS.items():
                path=work/name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text(source)
            out=work/'classes'
            out.mkdir()
            subprocess.run(['javac','--release','17','-proc:none','-d',str(out),
                            *map(str,sorted(work.rglob('*.java'))),*map(str,sorted(SRC.glob('*.java')))],
                           check=True,timeout=30)
            result=subprocess.check_output(['java','-cp',str(out),'Checks'],text=True,timeout=15)
            self.assertIn('MCC_PRESENTATION_FIXTURE_PASS',result)
