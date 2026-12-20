package com.mikeyphw.hooklab.modules.mcc;

import java.util.Arrays;

public final class MccPlacementChecks {
    private static void expect(int x,int y,int width,int height,int[] anchor) {
        int[] result = MccDiamondPlacement.position(width,height,72,40,8,68,anchor);
        if (!Arrays.equals(new int[]{x,y},result)) throw new AssertionError(Arrays.toString(result));
    }
    public static void main(String[] args) {
        expect(240,68,320,600,null);
        expect(120,80,320,600,new int[]{200,80,250,120});
        expect(68,80,320,600,new int[]{5,80,60,120});
        expect(240,8,320,600,new int[]{400,-200,500,-150});
        expect(8,8,20,20,null);
        expect(240,68,320,600,new int[]{1,2});
        expect(240,68,320,600,new int[]{10,10,10,20});
        System.out.println("MCC_PLACEMENT_PASS");
    }
}
